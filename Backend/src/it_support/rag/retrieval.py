"""Retrieve, fuse and rerank knowledge base documents."""

import re
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
from typing import Any, Literal

from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_pinecone import PineconeRerank
from pydantic import SecretStr

from it_support.config.settings import get_config, get_settings
from it_support.rag.vector_store import (
    get_dense_index,
    get_dense_store,
    get_sparse_index,
    get_sparse_store,
)


def search_chunks(
    query: str,
    top_k: int | None = None,
    metadata_filter: dict[str, Any] | None = None,
    mode: Literal["dense", "sparse", "hybrid"] = "hybrid",
    rerank: bool | None = None,
) -> list[Document]:
    """Retrieve and rerank relevant knowledge base passages.

    Supports dense retrieval, sparse retrieval and hybrid retrieval
    using Reciprocal Rank Fusion. Pinecone reranking is applied
    when enabled in the application configuration.
    """
    config = get_config()
    settings = get_settings()

    if not query.strip():
        raise ValueError("Query must not be empty")

    limit = config["retrieval"]["top_k"] if top_k is None else top_k

    if limit < 1:
        raise ValueError("top_k must be positive")

    candidate_k = limit * config["retrieval"]["candidate_multiplier"]

    search_kwargs = {
        "k": candidate_k,
        "filter": metadata_filter,
    }

    retriever: BaseRetriever

    # Dense retrieval
    if mode == "dense":
        retriever = get_dense_store().as_retriever(search_kwargs=search_kwargs)

    # Sparse retrieval
    elif mode == "sparse":
        retriever = get_sparse_store().as_retriever(search_kwargs=search_kwargs)

    # Hybrid retrieval with native RRF
    elif mode == "hybrid":
        retriever = EnsembleRetriever(
            retrievers=[
                get_dense_store().as_retriever(search_kwargs=search_kwargs),
                get_sparse_store().as_retriever(search_kwargs=search_kwargs),
            ],
            weights=config["retrieval"]["weights"],
            c=config["retrieval"]["rrf_k"],
            id_key="chunk_id",
        )

    else:
        raise ValueError("Invalid retrieval mode")

    # Retrieve and fuse candidate documents.
    documents = retriever.invoke(query)

    # Rerank candidate documents.
    reranker_enabled = (
        config["models"]["reranker_enabled"] if rerank is None else rerank
    )
    if reranker_enabled and documents:
        if not settings.pinecone_api_key:
            raise ValueError("Pinecone API key is missing")

        reranker = PineconeRerank(
            model=config["models"]["reranker"],
            top_n=min(
                config["retrieval"]["rerank_top_n"],
                len(documents),
            ),
            pinecone_api_key=SecretStr(settings.pinecone_api_key),
        )

        documents = list(reranker.compress_documents(documents, query))

    return documents[:limit]


def _normalize_page_number(value: Any) -> int | None:
    """Normalize numeric page metadata without inventing a page for other sources."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, float) and value.is_integer() and value > 0:
        return int(value)
    if isinstance(value, str) and value.isdigit() and int(value) > 0:
        return int(value)
    return None


_TURN_SOURCE_CACHE: ContextVar[dict[str, Document | None] | None] = ContextVar(
    "_TURN_SOURCE_CACHE",
    default=None,
)


@contextmanager
def reuse_source_verification() -> Iterator[None]:
    """Reuse verified source lookups strictly within a single request turn."""
    token = _TURN_SOURCE_CACHE.set({})
    try:
        yield
    finally:
        _TURN_SOURCE_CACHE.reset(token)


def get_source_chunks(
    chunk_ids: list[str],
    *,
    use_cache: bool = True,
) -> dict[str, Document | None]:
    """Verify several source chunks while sharing index and storage checks.

    Pass use_cache=False for final citation validation and reopening so stale
    in-turn eligibility results are never trusted.
    """
    unique_ids = list(dict.fromkeys(chunk_ids))
    if any(
        not re.fullmatch(r"[0-9a-f]{64}#[1-9][0-9]*", value) for value in unique_ids
    ):
        raise ValueError("Invalid chunk ID")
    if not unique_ids:
        return {}

    cache = _TURN_SOURCE_CACHE.get() if use_cache else None
    if cache is not None:
        missing_ids = [chunk_id for chunk_id in unique_ids if chunk_id not in cache]
        if not missing_ids:
            return {chunk_id: cache[chunk_id] for chunk_id in unique_ids}
        fetch_ids = missing_ids
    else:
        fetch_ids = unique_ids

    from it_support.rag.ingestion import get_storage_client, read_publication_marker

    config = get_config()
    dense_index = get_dense_index()
    sparse_index = get_sparse_index()
    namespace = config["pinecone"]["namespace"]
    storage_bucket = get_storage_client().storage.from_(
        config["storage"]["bucket_name"]
    )
    complete_documents: dict[tuple[str, str], bool] = {}
    document_ids = {value.split("#", 1)[0] for value in fetch_ids}
    with ThreadPoolExecutor(max_workers=4) as executor:
        dense_future = executor.submit(
            dense_index.fetch, ids=fetch_ids, namespace=namespace
        )
        sparse_future = executor.submit(
            sparse_index.fetch, ids=fetch_ids, namespace=namespace
        )
        marker_futures = {
            document_id: executor.submit(
                read_publication_marker, document_id, bucket=storage_bucket
            )
            for document_id in document_ids
        }
        dense_vectors = dense_future.result().vectors
        sparse_vectors = sparse_future.result().vectors
        markers = {
            document_id: future.result()
            for document_id, future in marker_futures.items()
        }
        list_futures: dict[tuple[str, str], Any] = {}
        for document_id, marker in markers.items():
            if marker is None or marker.get("state") != "active":
                complete_documents["dense", document_id] = False
                complete_documents["sparse", document_id] = False
                continue
            for index_name, index in (("dense", dense_index), ("sparse", sparse_index)):
                list_futures[index_name, document_id] = executor.submit(
                    _list_index_ids, index, document_id, namespace
                )
        for (index_name, document_id), future in list_futures.items():
            marker = markers[document_id]
            if not isinstance(marker, dict):
                continue
            expected_count = marker["expected_chunk_count"]
            expected_ids = {
                f"{document_id}#{index}" for index in range(1, expected_count + 1)
            }
            complete_documents[index_name, document_id] = (
                future.result() == expected_ids
            )

    verified: dict[str, Document | None] = {value: None for value in fetch_ids}
    storage_exists: dict[str, bool] = {}
    ineligible_statuses = {
        "draft",
        "unapproved",
        "pending",
        "retired",
        "withdrawn",
        "evaluation-only",
    }
    for chunk_id in fetch_ids:
        dense_vector = dense_vectors.get(chunk_id)
        sparse_vector = sparse_vectors.get(chunk_id)
        if (
            dense_vector is None
            or sparse_vector is None
            or not dense_vector.metadata
            or not sparse_vector.metadata
        ):
            continue

        metadata = dict(dense_vector.metadata)
        sparse_metadata = dict(sparse_vector.metadata)
        if metadata.get("chunk_id") != chunk_id:
            continue
        content = metadata.get("text")
        sparse_content = sparse_metadata.get("text")
        file_name = metadata.get("file_name")
        file_type = metadata.get("file_type")
        anchor = metadata.get("anchor")
        storage_path = metadata.get("storage_path")
        raw_status = metadata.get("status")
        sparse_raw_status = sparse_metadata.get("status")
        status = str(raw_status).strip().lower() if raw_status is not None else ""
        sparse_status = (
            str(sparse_raw_status).strip().lower()
            if sparse_raw_status is not None
            else ""
        )
        content_hash = metadata.get("content_hash")
        ingestion_signature = metadata.get("ingestion_signature")
        sparse_signature = sparse_metadata.get("ingestion_signature")
        raw_page_number = metadata.get("page_number")
        raw_sparse_page_number = sparse_metadata.get("page_number")
        page_number = _normalize_page_number(raw_page_number)
        sparse_page_number = _normalize_page_number(raw_sparse_page_number)
        document_id = chunk_id.split("#", 1)[0]
        chunk_count = metadata.get("chunk_count")
        marker = markers.get(document_id)
        if (
            marker is None
            or marker.get("state") != "active"
            or not isinstance(content, str)
            or not content.strip()
            or not isinstance(sparse_content, str)
            or sparse_content != content
            or not isinstance(file_name, str)
            or not file_name.strip()
            or not isinstance(file_type, str)
            or not file_type.strip()
            or not isinstance(anchor, str)
            or not anchor.strip()
            or not isinstance(storage_path, str)
            or not storage_path.strip()
            or storage_path != f"documents/{document_id}/original"
            or not isinstance(content_hash, str)
            or not re.fullmatch(r"[0-9a-f]{64}", content_hash)
            or sha256(content.encode("utf-8")).hexdigest() != content_hash
            or not isinstance(ingestion_signature, str)
            or ingestion_signature != marker.get("ingestion_signature")
            or sparse_signature != ingestion_signature
            or sparse_metadata.get("chunk_id") != chunk_id
            or sparse_metadata.get("file_name") != file_name
            or sparse_metadata.get("file_type") != file_type
            or sparse_metadata.get("anchor") != anchor
            or sparse_metadata.get("storage_path") != storage_path
            or sparse_metadata.get("content_hash") != content_hash
            or sparse_metadata.get("chunk_count") != chunk_count
            or sparse_status != status
            or sparse_page_number != page_number
            or not isinstance(chunk_count, int)
            or isinstance(chunk_count, bool)
            or chunk_count < 1
            or chunk_count != marker.get("expected_chunk_count")
            or (raw_page_number is not None and page_number is None)
            or (raw_sparse_page_number is not None and sparse_page_number is None)
            or status in ineligible_statuses
            or not complete_documents.get(("dense", document_id), False)
            or not complete_documents.get(("sparse", document_id), False)
        ):
            continue

        if storage_path not in storage_exists:
            storage_exists[storage_path] = bool(storage_bucket.exists(storage_path))
        if not storage_exists[storage_path]:
            continue

        if page_number is not None:
            metadata["page_number"] = page_number
        else:
            metadata.pop("page_number", None)
        verified[chunk_id] = Document(page_content=content, metadata=metadata)

    if cache is not None:
        cache.update(verified)
        return {chunk_id: cache[chunk_id] for chunk_id in unique_ids}
    return verified


def _list_index_ids(index: Any, document_id: str, namespace: str) -> set[str]:
    """Collect one document's IDs from a Pinecone index for completeness checks."""
    return {
        vector_id
        for page in index.list(prefix=f"{document_id}#", namespace=namespace)
        for vector_id in page
    }


def get_source_chunk(chunk_id: str, *, use_cache: bool = True) -> Document | None:
    """Resolve one verified active chunk for an authorized citation request."""
    return get_source_chunks([chunk_id], use_cache=use_cache)[chunk_id]


def verify_documents(documents: list[Document]) -> tuple[list[Document], bool]:
    """Keep only retrieved documents whose exact source still verifies."""
    verified: list[Document] = []
    seen_ids: set[str] = set()
    chunk_ids = list(
        dict.fromkeys(
            metadata["chunk_id"]
            for document in documents
            for metadata in [document.metadata]
            if isinstance(metadata.get("chunk_id"), str)
        )
    )
    try:
        verified_by_id = get_source_chunks(chunk_ids)
    except Exception:  # noqa: BLE001
        return [], True

    for document in documents:
        metadata = document.metadata
        chunk_id = metadata.get("chunk_id")
        if not isinstance(chunk_id, str) or not chunk_id or chunk_id in seen_ids:
            continue

        verified_document = verified_by_id.get(chunk_id)
        if (
            verified_document is None
            or not isinstance(verified_document.metadata.get("file_name"), str)
            or not isinstance(verified_document.metadata.get("anchor"), str)
        ):
            continue

        seen_ids.add(chunk_id)
        verified.append(verified_document)

    return verified, False


def format_citation(document: Document) -> dict[str, Any]:
    """Convert verified source metadata into the shared citation dictionary."""
    metadata = document.metadata
    page_number = metadata.get("page_number")

    return {
        "chunk_id": str(metadata["chunk_id"]),
        "file_name": str(metadata["file_name"]),
        "anchor": str(metadata["anchor"]),
        "page_number": page_number
        if isinstance(page_number, int) and not isinstance(page_number, bool)
        else None,
        "content_hash": str(metadata["content_hash"]),
    }
