"""Manage Pinecone indexes, embeddings and LangChain vector stores."""

from functools import lru_cache

from langchain_pinecone import (
    PineconeSparseEmbeddings,
    PineconeSparseVectorStore,
    PineconeVectorStore,
)
from langchain_pinecone._utilities import DistanceStrategy
from pinecone import Pinecone, ServerlessSpec
from pinecone.db_data import Index
from pydantic import SecretStr

from it_support.config.settings import get_config, get_settings
from it_support.rag.embeddings import get_dense_embeddings


@lru_cache(maxsize=1)
def get_client() -> Pinecone:
    """Initialize and reuse the authenticated Pinecone client."""
    settings = get_settings()

    if not settings.pinecone_api_key:
        raise ValueError("Pinecone API key is missing")

    return Pinecone(api_key=settings.pinecone_api_key)


def ensure_indexes() -> None:
    """Create missing dense and sparse indexes before ingestion.

    Existing indexes and their stored vectors are preserved.
    """
    config = get_config()
    pinecone = config["pinecone"]
    client = get_client()

    spec = ServerlessSpec(
        cloud=pinecone["cloud"],
        region=pinecone["region"],
    )

    existing_indexes = set(client.list_indexes().names())

    if pinecone["dense_index_name"] not in existing_indexes:
        client.create_index(
            name=pinecone["dense_index_name"],
            vector_type="dense",
            dimension=config["models"]["dense_dimension"],
            metric=pinecone["dense_metric"],
            spec=spec,
        )

    if pinecone["sparse_index_name"] not in existing_indexes:
        client.create_index(
            name=pinecone["sparse_index_name"],
            vector_type="sparse",
            metric=pinecone["sparse_metric"],
            spec=spec,
        )


@lru_cache(maxsize=1)
def get_dense_index() -> Index:
    """Connect to the dense index and validate its configuration."""
    config = get_config()
    client = get_client()

    description = client.describe_index(config["pinecone"]["dense_index_name"])

    if description.dimension != config["models"]["dense_dimension"]:
        raise ValueError("Dense index dimension mismatch")

    if description.metric != config["pinecone"]["dense_metric"]:
        raise ValueError("Dense index metric mismatch")

    return client.Index(host=description.host)


@lru_cache(maxsize=1)
def get_sparse_index() -> Index:
    """Connect to the sparse index and validate its configuration."""
    config = get_config()
    client = get_client()

    description = client.describe_index(config["pinecone"]["sparse_index_name"])

    if description.metric != config["pinecone"]["sparse_metric"]:
        raise ValueError("Sparse index metric mismatch")

    return client.Index(host=description.host)


@lru_cache(maxsize=1)
def get_dense_store() -> PineconeVectorStore:
    """Initialize the dense vector store for semantic retrieval."""
    config = get_config()

    return PineconeVectorStore(
        index=get_dense_index(),
        embedding=get_dense_embeddings(),
        namespace=config["pinecone"]["namespace"],
        distance_strategy=DistanceStrategy.COSINE,
        text_key="text",
    )


@lru_cache(maxsize=1)
def get_sparse_store() -> PineconeSparseVectorStore:
    """Initialize the sparse vector store for keyword retrieval."""
    config = get_config()
    settings = get_settings()

    if not settings.pinecone_api_key:
        raise ValueError("Pinecone API key is missing")

    embeddings = PineconeSparseEmbeddings(
        model=config["models"]["sparse_embedding"],
        batch_size=config["chunking"]["batch_size"],
        pinecone_api_key=SecretStr(settings.pinecone_api_key),
    )

    return PineconeSparseVectorStore(
        index=get_sparse_index(),
        embedding=embeddings,
        namespace=config["pinecone"]["namespace"],
        distance_strategy=DistanceStrategy.MAX_INNER_PRODUCT,
        text_key="text",
    )


def clear_vectors() -> None:
    """Delete all vectors from both configured Pinecone namespaces.

    Preserve the indexes and original Supabase Storage documents.
    Run this function manually only when a complete reset is required.
    """
    namespace = get_config()["pinecone"]["namespace"]

    dense_index = get_dense_index()
    sparse_index = get_sparse_index()

    dense_index.delete(delete_all=True, namespace=namespace)
    sparse_index.delete(delete_all=True, namespace=namespace)
