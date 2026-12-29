"""Initialize and reuse the configured dense embedding model."""

from functools import lru_cache

from langchain_huggingface import HuggingFaceEmbeddings

from it_support.config.settings import get_config


@lru_cache(maxsize=1)
def get_dense_embeddings() -> HuggingFaceEmbeddings:
    """Load and reuse the embedding model for indexing and retrieval."""
    config = get_config()

    return HuggingFaceEmbeddings(
        model_name=config["models"]["dense_embedding"],
        encode_kwargs={
            "normalize_embeddings": config["models"]["normalize_embeddings"]
        },
    )
