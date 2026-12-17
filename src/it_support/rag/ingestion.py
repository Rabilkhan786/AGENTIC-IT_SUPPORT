"""Ingest and maintain knowledge base documents."""

from functools import lru_cache
from hashlib import sha256
from itertools import batched
from pathlib import Path
from typing import Any

from supabase import Client, create_client
from supabase.client import ClientOptions

from it_support.config.settings import (
    PROJECT_ROOT,
    get_config,
    get_settings,
)
from it_support.rag.loaders import load_document
from it_support.rag.text_processing import chunk_document
from it_support.rag.vector_store import (
    get_dense_index,
    get_dense_store,
    get_sparse_index,
    get_sparse_store,
)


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
) -> dict[str, Any]:
    """Load, split, store and index a knowledge base document.

    Use shared chunk identifiers across dense and sparse indexes
    and avoid indexing chunks that already exist.
    """
    config = get_config()

    namespace = config["pinecone"]["namespace"]
    batch_size = config["chunking"]["batch_size"]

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

    expected_ids = {
        chunk.metadata["chunk_id"] for chunk in chunks
    }

    # Upload the original document to Supabase Storage.
    bucket = get_storage_client().storage.from_(
        config["storage"]["bucket_name"]
    )

    if not bucket.exists(storage_path):
        bucket.upload(
            storage_path,
            content,
            {
                "content-type": "application/octet-stream",
                "upsert": "false",
            },
        )

    # Initialize native LangChain vector stores.
    indexes = (
        (get_dense_index(), get_dense_store()),
        (get_sparse_index(), get_sparse_store()),
    )

    # Index missing chunks in both vector stores.
    for index, store in indexes:
        existing_ids = {
            vector_id
            for page in index.list(
                prefix=f"{document_id}#",
                namespace=namespace,
            )
            for vector_id in page
        }

        if not existing_ids.issubset(expected_ids):
            raise ValueError(
                "Incompatible existing chunks. "
                "Remove the document before reindexing."
            )

        missing_chunks = [
            chunk
            for chunk in chunks
            if chunk.metadata["chunk_id"] not in existing_ids
        ]

        for batch in batched(missing_chunks, batch_size):
            store.add_documents(
                list(batch),
                ids=[
                    chunk.metadata["chunk_id"]
                    for chunk in batch
                ],
            )

    # Verify that both indexes contain the expected chunk IDs.
    for index, _ in indexes:
        indexed_ids = {
            vector_id
            for page in index.list(
                prefix=f"{document_id}#",
                namespace=namespace,
            )
            for vector_id in page
        }

        if indexed_ids != expected_ids:
            raise RuntimeError("Document indexing is not yet verified")

    return {
        "document_id": document_id,
        "file_name": path.name,
        "storage_path": storage_path,
        "chunk_count": len(chunks),
        "status": "indexed",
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

    if (
        len(document_id) != 64
        or any(char not in "0123456789abcdef" for char in document_id)
    ):
        raise ValueError("Invalid document ID")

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

        if any(
            index.list(
                prefix=f"{document_id}#",
                namespace=namespace,
            )
        ):
            raise RuntimeError("Vector deletion is not yet verified")

    # Remove the original source after vector deletion.
    bucket = get_storage_client().storage.from_(
        config["storage"]["bucket_name"]
    )

    bucket.remove([f"documents/{document_id}/original"])


def main() -> None:
    """Execute the offline ingestion pipeline for all knowledge base files.

    Discover supported documents in the configured data directory
    and process each document through the existing ingestion workflow.
    """
    config = get_config()
    data_dir = PROJECT_ROOT / config["paths"]["data_dir"]

    if not data_dir.is_dir():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    supported_extensions = {".pdf", ".docx", ".md", ".txt"}

    for path in sorted(data_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in supported_extensions:
            print(f"Processing: {path.name}")

            result = ingest_source(path)

            print(result)

    print("Offline ingestion completed.")


if __name__ == "__main__":
    main()