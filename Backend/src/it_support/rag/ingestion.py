"""Ingest and maintain knowledge base documents."""

import json
import logging
import time
from functools import lru_cache
from hashlib import sha256
from itertools import batched
from pathlib import Path
from typing import Any

import yaml
from supabase import Client, create_client
from supabase.client import ClientOptions

from it_support.config.settings import PROJECT_ROOT, get_config, get_settings
from it_support.observability.logging import configure_logging
from it_support.rag.loaders import load_document
from it_support.rag.text_processing import chunk_document
from it_support.rag.vector_store import (
    ensure_indexes,
    get_dense_index,
    get_dense_store,
    get_sparse_index,
    get_sparse_store,
)

logger = logging.getLogger(__name__)

PUBLICATION_STATES = frozenset({"staged", "active", "withdrawn"})


def _is_valid_digest(value: Any) -> bool:
    """Check that a value is a lowercase 64-character SHA-256 hex digest."""
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(char in "0123456789abcdef" for char in value)
    )


def _validate_document_id(document_id: str) -> None:
    """Reject invalid document IDs before touching Storage or Pinecone."""
    if not _is_valid_digest(document_id):
        raise ValueError("Invalid document ID")


def publication_marker_path(document_id: str) -> str:
    """Return the private Storage path for a document's eligibility marker."""
    _validate_document_id(document_id)
    return f"documents/{document_id}/publication.json"


def build_ingestion_signature(excluded_pages: set[int] | None = None) -> str:
    """Compute the effective ingestion signature from active settings and exclusions."""
    config = get_config()
    return sha256(
        json.dumps(
            {
                "chunk_size": config["chunking"]["chunk_size"],
                "chunk_overlap": config["chunking"]["chunk_overlap"],
                "excluded_pages": sorted(excluded_pages or set()),
                "dense_embedding": config["models"]["dense_embedding"],
                "dense_dimension": config["models"]["dense_dimension"],
                "normalize_embeddings": config["models"]["normalize_embeddings"],
                "sparse_embedding": config["models"]["sparse_embedding"],
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


def read_publication_marker(
    document_id: str,
    bucket: Any | None = None,
) -> dict[str, Any] | None:
    """Read and validate a document's publication.json eligibility marker.

    Returns None when the marker is missing, unreadable or invalid so callers
    fail closed instead of assuming a source is active.
    """
    _validate_document_id(document_id)
    config = get_config()
    storage_bucket = bucket or get_storage_client().storage.from_(
        config["storage"]["bucket_name"]
    )
    marker_path = publication_marker_path(document_id)
    try:
        raw = storage_bucket.download(marker_path)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(raw, (bytes, bytearray, str)):
        return None
    try:
        data = json.loads(
            raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else raw
        )
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None

    expected_count = data.get("expected_chunk_count")
    superseded_by = data.get("superseded_by")
    if (
        data.get("document_id") != document_id
        or not isinstance(expected_count, int)
        or isinstance(expected_count, bool)
        or expected_count < 1
        or not _is_valid_digest(data.get("ingestion_signature"))
        or data.get("state") not in PUBLICATION_STATES
        or (superseded_by is not None and not _is_valid_digest(superseded_by))
    ):
        return None
    return data


def write_publication_marker(
    document_id: str,
    *,
    expected_chunk_count: int,
    ingestion_signature: str,
    state: str,
    superseded_by: str | None = None,
    bucket: Any | None = None,
) -> dict[str, Any]:
    """Persist a validated publication.json marker next to the private original."""
    _validate_document_id(document_id)
    if (
        not isinstance(expected_chunk_count, int)
        or isinstance(expected_chunk_count, bool)
        or expected_chunk_count < 1
    ):
        raise ValueError("expected_chunk_count must be a positive integer")
    if not _is_valid_digest(ingestion_signature):
        raise ValueError("Invalid ingestion signature")
    if state not in PUBLICATION_STATES:
        raise ValueError(f"Invalid publication state: {state}")
    if superseded_by is not None and not _is_valid_digest(superseded_by):
        raise ValueError("Invalid superseded_by document ID")

    marker: dict[str, Any] = {
        "document_id": document_id,
        "expected_chunk_count": expected_chunk_count,
        "ingestion_signature": ingestion_signature,
        "state": state,
    }
    if superseded_by is not None:
        marker["superseded_by"] = superseded_by

    config = get_config()
    storage_bucket = bucket or get_storage_client().storage.from_(
        config["storage"]["bucket_name"]
    )
    payload = json.dumps(marker, sort_keys=True, separators=(",", ":")).encode("utf-8")
    storage_bucket.upload(
        publication_marker_path(document_id),
        payload,
        {
            "content-type": "application/json",
            "upsert": "true",
        },
    )
    return marker


def _verify_index_vectors(
    index: Any,
    document_id: str,
    namespace: str,
    batch_size: int,
    expected_ids: set[str],
    expected_metadata: dict[str, dict[str, Any]],
) -> set[str]:
    """Verify one index contains complete vectors with matching source text."""
    existing_ids = {
        vector_id
        for page in index.list(prefix=f"{document_id}#", namespace=namespace)
        for vector_id in page
    }
    if not existing_ids.issubset(expected_ids):
        raise ValueError(
            "Incompatible existing chunks. Remove the document before reindexing."
        )

    for vector_id_batch in batched(sorted(existing_ids), batch_size):
        response = index.fetch(
            ids=list(vector_id_batch),
            namespace=namespace,
        )
        for vector_id in vector_id_batch:
            vector = response.vectors.get(vector_id)
            metadata = vector.metadata if vector else None
            expected = expected_metadata[vector_id]
            if metadata is None or any(
                metadata.get(key) != value for key, value in expected.items()
            ):
                raise ValueError(
                    "Existing chunk metadata is incompatible. "
                    "Remove the document before reindexing."
                )

            stored_text = metadata.get("text")
            if (
                not isinstance(stored_text, str)
                or sha256(stored_text.encode("utf-8")).hexdigest()
                != expected["content_hash"]
            ):
                raise ValueError("Existing chunk content is incompatible.")

    return existing_ids


@lru_cache(maxsize=1)
def get_storage_client() -> Client:
    """Initialize and reuse the authorized Supabase Storage client."""
    config = get_config()
    settings = get_settings()

    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise ValueError("Supabase Storage configuration is missing")

    return create_client(
        settings.supabase_url,
        settings.supabase_service_role_key,
        options=ClientOptions(
            storage_client_timeout=config["storage"]["timeout_seconds"]
        ),
    )


def ingest_source(
    path: Path,
    excluded_pages: set[int] | None = None,
    *,
    activate: bool = True,
) -> dict[str, Any]:
    """Load, split, store and index a knowledge base document.

    Use shared chunk identifiers across dense and sparse indexes
    and avoid indexing chunks that already exist. Markdown documents
    with retired, withdrawn or evaluation-only frontmatter are skipped.
    """
    config = get_config()

    if path.suffix.lower() == ".md":
        lines = path.read_text(encoding="utf-8").splitlines()

        if lines and lines[0].strip() == "---":
            try:
                end = lines[1:].index("---") + 1
            except ValueError:
                end = None

            if end is not None:
                frontmatter = yaml.safe_load("\n".join(lines[1:end]))
                status = (
                    str(frontmatter.get("status", ""))
                    .strip()
                    .lower()
                    .replace("_", "-")
                    .replace(" ", "-")
                    if isinstance(frontmatter, dict)
                    else ""
                )

                if status in {
                    "draft",
                    "unapproved",
                    "pending",
                    "retired",
                    "withdrawn",
                    "evaluation-only",
                }:
                    document_id = sha256(path.read_bytes()).hexdigest()
                    return {
                        "document_id": document_id,
                        "file_name": path.name,
                        "status": "skipped",
                    }

    namespace = config["pinecone"]["namespace"]
    batch_size = config["chunking"]["batch_size"]
    excluded_pages = excluded_pages or set()

    # Load and split the source document.
    documents = load_document(path)
    chunks = chunk_document(documents, excluded_pages)

    if not chunks:
        raise ValueError("Document contains no indexable chunks")

    # Generate a unique identifier from the original file content.
    content = path.read_bytes()
    document_id = sha256(content).hexdigest()
    storage_path = f"documents/{document_id}/original"

    # Assign shared chunk IDs and source metadata.
    for ordinal, chunk in enumerate(chunks, start=1):
        chunk.id = f"{document_id}#{ordinal}"

        chunk.metadata.update(
            {
                "chunk_id": chunk.id,
                "chunk_index": ordinal,
                "chunk_count": len(chunks),
                "storage_path": storage_path,
            }
        )

    expected_ids = {chunk.metadata["chunk_id"] for chunk in chunks}

    ingestion_signature = build_ingestion_signature(excluded_pages)

    expected_metadata = {
        chunk.metadata["chunk_id"]: {
            "content_hash": sha256(chunk.page_content.encode("utf-8")).hexdigest(),
            "ingestion_signature": ingestion_signature,
            "chunk_index": chunk.metadata["chunk_index"],
            "chunk_count": chunk.metadata["chunk_count"],
            "file_name": chunk.metadata["file_name"],
            "file_type": chunk.metadata["file_type"],
            "storage_path": chunk.metadata["storage_path"],
            "anchor": chunk.metadata["anchor"],
        }
        for chunk in chunks
    }

    for chunk in chunks:
        if "page_number" in chunk.metadata:
            expected_metadata[chunk.metadata["chunk_id"]]["page_number"] = (
                chunk.metadata["page_number"]
            )
        chunk.metadata.update(expected_metadata[chunk.metadata["chunk_id"]])

    indexes = (
        (get_dense_index(), get_dense_store()),
        (get_sparse_index(), get_sparse_store()),
    )
    existing_by_index = []

    # Validate both indexes before writing either index or Storage.
    for index, store in indexes:
        existing_ids = _verify_index_vectors(
            index,
            document_id,
            namespace,
            batch_size,
            expected_ids,
            expected_metadata,
        )

        existing_by_index.append((index, store, existing_ids))

    # Check existing eligibility marker before mutating Storage or Pinecone.
    bucket = get_storage_client().storage.from_(config["storage"]["bucket_name"])
    existing_marker = read_publication_marker(document_id, bucket=bucket)
    if (
        existing_marker is not None
        and existing_marker["ingestion_signature"] != ingestion_signature
    ):
        raise ValueError(
            "Existing publication signature mismatch. "
            "Cannot safely overwrite same-ID vectors."
        )

    already_complete = (
        existing_marker is not None
        and existing_marker["state"] == "active"
        and existing_marker["expected_chunk_count"] == len(chunks)
        and all(
            existing_ids == expected_ids for _, _, existing_ids in existing_by_index
        )
    )
    if not already_complete:
        write_publication_marker(
            document_id,
            expected_chunk_count=len(chunks),
            ingestion_signature=ingestion_signature,
            state="staged",
            bucket=bucket,
        )

    # Upload the original document to Supabase Storage.
    if not bucket.exists(storage_path):
        bucket.upload(
            storage_path,
            content,
            {
                "content-type": "application/octet-stream",
                "upsert": "false",
            },
        )

    # Index missing chunks in both vector stores.
    for index, store, existing_ids in existing_by_index:
        missing_chunks = [
            chunk for chunk in chunks if chunk.metadata["chunk_id"] not in existing_ids
        ]

        for batch in batched(missing_chunks, batch_size):
            store.add_documents(
                list(batch),
                ids=[chunk.metadata["chunk_id"] for chunk in batch],
            )

    # Pinecone is eventually consistent, so allow recent writes to become visible.
    for attempt in range(5):
        verified = True

        for index, _, _ in existing_by_index:
            indexed_ids = _verify_index_vectors(
                index,
                document_id,
                namespace,
                batch_size,
                expected_ids,
                expected_metadata,
            )

            if indexed_ids != expected_ids:
                verified = False
                break

        if verified:
            break

        if attempt < 4:
            logger.warning(
                "Pinecone verification delayed; retrying (%s/5)",
                attempt + 1,
            )
            time.sleep(2)
    else:
        raise RuntimeError("Document indexing is not yet verified")

    if not bucket.exists(storage_path):
        raise RuntimeError("Original document is missing from Storage")

    if activate and not already_complete:
        write_publication_marker(
            document_id,
            expected_chunk_count=len(chunks),
            ingestion_signature=ingestion_signature,
            state="active",
            bucket=bucket,
        )
    elif activate and already_complete:
        # Already active with matching signature, chunk count and verified vectors.
        pass

    return {
        "document_id": document_id,
        "file_name": path.name,
        "storage_path": storage_path,
        "chunk_count": len(chunks),
        "ingestion_signature": ingestion_signature,
        "status": "indexed" if activate else "staged",
    }


def list_sources() -> list[str]:
    """Identify indexed source documents using their vector ID prefixes."""
    config = get_config()
    namespace = config["pinecone"]["namespace"]

    return sorted(
        {
            vector_id.split("#", 1)[0]
            for index in (
                get_dense_index(),
                get_sparse_index(),
            )
            for page in index.list(namespace=namespace)
            for vector_id in page
            if "#" in vector_id
        }
    )


def delete_source(document_id: str) -> None:
    """Remove all chunks of a document and its original Storage object."""
    config = get_config()
    namespace = config["pinecone"]["namespace"]
    batch_size = config["chunking"]["batch_size"]

    _validate_document_id(document_id)

    indexes = (
        (get_dense_index(), get_dense_store()),
        (get_sparse_index(), get_sparse_store()),
    )

    # Delete vectors belonging to the selected document.
    for index, store in indexes:
        vector_ids = [
            vector_id
            for page in index.list(
                prefix=f"{document_id}#",
                namespace=namespace,
            )
            for vector_id in page
        ]

        for batch in batched(vector_ids, batch_size):
            store.delete(
                ids=list(batch),
                namespace=namespace,
            )

        for attempt in range(5):
            remaining_ids = [
                vector_id
                for page in index.list(
                    prefix=f"{document_id}#",
                    namespace=namespace,
                )
                for vector_id in page
            ]

            if not remaining_ids:
                break

            if attempt < 4:
                time.sleep(2)
        else:
            raise RuntimeError("Vector deletion is not yet verified")

    # Remove the original source after vector deletion.
    bucket = get_storage_client().storage.from_(config["storage"]["bucket_name"])

    bucket.remove([f"documents/{document_id}/original"])


def withdraw_source(
    document_id: str,
    *,
    delete_vectors: bool = True,
    delete_original: bool = False,
    superseded_by: str | None = None,
) -> dict[str, Any]:
    """Make a source ineligible first, then optionally remove vectors and original.

    Storage and Pinecone writes are independent, so partial cleanup leaves the
    source withdrawn and ineligible for retrieval and citation reopening.
    """
    _validate_document_id(document_id)
    if superseded_by is not None:
        _validate_document_id(superseded_by)

    config = get_config()
    bucket = get_storage_client().storage.from_(config["storage"]["bucket_name"])
    marker = read_publication_marker(document_id, bucket=bucket)
    if marker is None:
        raise ValueError("Publication marker not found for withdrawal")

    # Flip eligibility to withdrawn BEFORE deleting any vectors.
    write_publication_marker(
        document_id,
        expected_chunk_count=marker["expected_chunk_count"],
        ingestion_signature=marker["ingestion_signature"],
        state="withdrawn",
        superseded_by=superseded_by or marker.get("superseded_by"),
        bucket=bucket,
    )

    vectors_deleted = False
    original_deleted = False
    if delete_vectors:
        namespace = config["pinecone"]["namespace"]
        batch_size = config["chunking"]["batch_size"]
        for index, store in (
            (get_dense_index(), get_dense_store()),
            (get_sparse_index(), get_sparse_store()),
        ):
            vector_ids = [
                vector_id
                for page in index.list(
                    prefix=f"{document_id}#",
                    namespace=namespace,
                )
                for vector_id in page
            ]
            for batch in batched(vector_ids, batch_size):
                store.delete(ids=list(batch), namespace=namespace)

            for attempt in range(5):
                remaining_ids = [
                    vector_id
                    for page in index.list(
                        prefix=f"{document_id}#",
                        namespace=namespace,
                    )
                    for vector_id in page
                ]
                if not remaining_ids:
                    break
                if attempt < 4:
                    time.sleep(2)
            else:
                raise RuntimeError(
                    "Vector removal after withdrawal is not yet verified"
                )
        vectors_deleted = True

        if delete_original:
            bucket.remove([f"documents/{document_id}/original"])
            original_deleted = True

    return {
        "document_id": document_id,
        "state": "withdrawn",
        "superseded_by": superseded_by or marker.get("superseded_by"),
        "vectors_deleted": vectors_deleted,
        "original_deleted": original_deleted,
    }


def replace_source(
    old_document_id: str,
    new_path: Path,
    excluded_pages: set[int] | None = None,
) -> dict[str, Any]:
    """Stage and verify a replacement before activating it and retiring the old source.

    Rejects unsafe same-ID overwrites when ingestion settings change. Preserves
    the previously active source if staging or verification fails.
    """
    _validate_document_id(old_document_id)
    new_document_id = sha256(new_path.read_bytes()).hexdigest()
    config = get_config()
    bucket = get_storage_client().storage.from_(config["storage"]["bucket_name"])

    if new_document_id == old_document_id:
        old_marker = read_publication_marker(old_document_id, bucket=bucket)
        new_signature = build_ingestion_signature(excluded_pages)
        if (
            old_marker is not None
            and old_marker["ingestion_signature"] != new_signature
        ):
            raise ValueError(
                "Cannot safely overwrite active same-ID vectors with changed "
                "ingestion settings."
            )

    staged = ingest_source(new_path, excluded_pages=excluded_pages, activate=False)
    if staged["status"] == "skipped":
        return {
            "old_document_id": old_document_id,
            "new_document_id": staged["document_id"],
            "status": "skipped",
        }

    # Activate replacement only after staging and dual-index verification succeed.
    write_publication_marker(
        staged["document_id"],
        expected_chunk_count=staged["chunk_count"],
        ingestion_signature=staged["ingestion_signature"],
        state="active",
        bucket=bucket,
    )

    old_retired = False
    if staged["document_id"] != old_document_id:
        old_marker = read_publication_marker(old_document_id, bucket=bucket)
        if old_marker is not None:
            write_publication_marker(
                old_document_id,
                expected_chunk_count=old_marker["expected_chunk_count"],
                ingestion_signature=old_marker["ingestion_signature"],
                state="withdrawn",
                superseded_by=staged["document_id"],
                bucket=bucket,
            )
            old_retired = True

    return {
        "old_document_id": old_document_id,
        "new_document_id": staged["document_id"],
        "storage_path": staged["storage_path"],
        "chunk_count": staged["chunk_count"],
        "ingestion_signature": staged["ingestion_signature"],
        "old_retired": old_retired,
        "status": "replaced",
    }


def reconcile_source(document_id: str) -> dict[str, Any]:
    """Inspect actual Storage and dual-index state without blindly retrying writes."""
    _validate_document_id(document_id)
    config = get_config()
    namespace = config["pinecone"]["namespace"]
    bucket = get_storage_client().storage.from_(config["storage"]["bucket_name"])
    storage_path = f"documents/{document_id}/original"
    original_exists = bool(bucket.exists(storage_path))
    marker = read_publication_marker(document_id, bucket=bucket)

    issues: list[str] = []
    if not original_exists:
        issues.append("missing_original")
    if marker is None:
        issues.append("missing_or_invalid_marker")

    dense_ids = {
        vector_id
        for page in get_dense_index().list(
            prefix=f"{document_id}#", namespace=namespace
        )
        for vector_id in page
    }
    sparse_ids = {
        vector_id
        for page in get_sparse_index().list(
            prefix=f"{document_id}#", namespace=namespace
        )
        for vector_id in page
    }

    if dense_ids != sparse_ids:
        issues.append("index_id_mismatch")

    expected_ids: set[str] | None = None
    if marker is not None:
        expected_ids = {
            f"{document_id}#{index}"
            for index in range(1, marker["expected_chunk_count"] + 1)
        }
        if marker["state"] == "active":
            if dense_ids != expected_ids or sparse_ids != expected_ids:
                issues.append("chunk_count_mismatch")
        elif marker["state"] == "withdrawn" and (dense_ids or sparse_ids):
            issues.append("withdrawn_vectors_remaining")

    consistent = not issues
    eligible = bool(consistent and marker is not None and marker["state"] == "active")
    return {
        "document_id": document_id,
        "marker": marker,
        "original_exists": original_exists,
        "dense_count": len(dense_ids),
        "sparse_count": len(sparse_ids),
        "consistent": consistent,
        "eligible": eligible,
        "issues": issues,
    }


def main() -> None:
    """Run the complete offline document ingestion pipeline."""
    configure_logging()
    logger.info("Offline ingestion started", extra={"event": "ingestion_started"})

    config = get_config()
    data_dir = PROJECT_ROOT / config["paths"]["data_dir"]

    if not data_dir.is_dir():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    ensure_indexes()

    supported_extensions = {".pdf", ".docx", ".md", ".txt"}

    for path in sorted(data_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in supported_extensions:
            print(f"Processing: {path.name}")

            result = ingest_source(path)
            logger.info(
                "Source ingestion completed",
                extra={"event": "source_ingested", "status": result["status"]},
            )

            print(result)

    logger.info(
        "Offline ingestion completed",
        extra={"event": "ingestion_completed", "status": "success"},
    )
    print("Offline ingestion completed.")


if __name__ == "__main__":
    main()
