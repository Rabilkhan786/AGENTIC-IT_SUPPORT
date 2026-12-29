"""Create the configured Groq chat model used by the answer workflow."""

from functools import lru_cache

from langchain_groq import ChatGroq
from pydantic import SecretStr

from it_support.config.settings import get_config, get_settings


@lru_cache(maxsize=1)
def get_llm() -> ChatGroq:
    """Initialize and reuse the configured Groq LLM for workflow nodes."""
    config = get_config()["llm"]
    phase9_config = get_config()["phase9"]
    settings = get_settings()

    if not settings.groq_api_key:
        raise ValueError("Groq API key is missing")

    return ChatGroq(
        model=config["model"],
        temperature=config["temperature"],
        max_tokens=config["max_tokens"],
        timeout=float(phase9_config["max_elapsed_seconds"]),
        max_retries=int(phase9_config["max_retries"]),
        api_key=SecretStr(settings.groq_api_key),
    )
