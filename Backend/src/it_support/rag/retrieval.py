"""Retrieve, fuse and rerank knowledge base documents."""

from typing import Any, Literal

from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from langchain_pinecone import PineconeRerank
from pydantic import SecretStr

from it_support.config.settings import get_config, get_settings
from it_support.rag.vector_store import (
    get_dense_store,
    get_sparse_store,
)


def search_chunks(
    query: str,
    top_k: int | None = None,
    metadata_filter: dict[str, Any] | None = None,
    mode: Literal["dense", "sparse", "hybrid"] = "hybrid",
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

    limit = (
        config["retrieval"]["top_k"]
        if top_k is None
        else top_k
    )

    if limit < 1:
        raise ValueError("top_k must be positive")

    candidate_k = limit * config["retrieval"]["candidate_multiplier"]

    search_kwargs = {
        "k": candidate_k,
        "filter": metadata_filter,
    }

    # Dense retrieval
    if mode == "dense":
        retriever = get_dense_store().as_retriever(
            search_kwargs=search_kwargs
        )

    # Sparse retrieval
    elif mode == "sparse":
        retriever = get_sparse_store().as_retriever(
            search_kwargs=search_kwargs
        )

    # Hybrid retrieval with native RRF
    elif mode == "hybrid":
        retriever = EnsembleRetriever(
            retrievers=[
                get_dense_store().as_retriever(
                    search_kwargs=search_kwargs
                ),
                get_sparse_store().as_retriever(
                    search_kwargs=search_kwargs
                ),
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
    if config["models"]["reranker_enabled"] and documents:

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

        documents = list(
            reranker.compress_documents(documents, query)
        )

    return documents[:limit]