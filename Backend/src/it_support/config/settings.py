"""Load application configuration and environment credentials."""

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[4]
YAML_PATH = Path(__file__).with_name("config.yaml")


class Settings(BaseSettings):
    """Manage environment variables and external service credentials."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_prefix="IT_SUPPORT_",
        extra="ignore",
        populate_by_name=True,
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: Any,
        env_settings: Any,
        dotenv_settings: Any,
        file_secret_settings: Any,
    ) -> tuple[Any, ...]:
        """Prefer the project dotenv file so stale process secrets cannot win."""
        return (
            init_settings,
            dotenv_settings,
            env_settings,
            file_secret_settings,
        )

    server_actor_id: str | None = None

    reviewer_actor_id: str | None = Field(
        default=None,
        validation_alias="REVIEWER_ACTOR_ID",
        repr=False,
    )

    reviewer_auth_token: str | None = Field(
        default=None,
        validation_alias="REVIEWER_AUTH_TOKEN",
        repr=False,
    )

    environment: Literal["local", "test", "production"] = "local"

    frontend_origin: str = Field(
        default="http://localhost:5173",
        validation_alias="IT_SUPPORT_FRONTEND_ORIGIN",
    )

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    supabase_db_url: str | None = Field(
        default=None,
        validation_alias="SUPABASE_DB_URL",
        repr=False,
    )

    supabase_url: str | None = Field(
        default=None,
        validation_alias="SUPABASE_URL",
    )

    supabase_service_role_key: str | None = Field(
        default=None,
        validation_alias="SUPABASE_SERVICE_ROLE_KEY",
        repr=False,
    )

    pinecone_api_key: str | None = Field(
        default=None,
        validation_alias="PINECONE_API_KEY",
        repr=False,
    )

    groq_api_key: str | None = Field(
        default=None,
        validation_alias="GROQ_API_KEY",
        repr=False,
    )

    tavily_api_key: str | None = Field(
        default=None,
        validation_alias="TAVILY_API_KEY",
        repr=False,
    )

    langsmith_api_key: str | None = Field(
        default=None,
        validation_alias="LANGSMITH_API_KEY",
        repr=False,
    )

    langsmith_project: str = Field(
        default="enterprise-it-support-copilot",
        validation_alias="LANGSMITH_PROJECT",
    )

    github_personal_access_token: str | None = Field(
        default=None,
        validation_alias="GITHUB_PERSONAL_ACCESS_TOKEN",
        repr=False,
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load and cache environment variables and credentials."""
    return Settings()


@lru_cache(maxsize=1)
def get_config() -> dict[str, Any]:
    """Load and cache non-secret application configuration from YAML."""
    with YAML_PATH.open(encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise TypeError("Invalid YAML configuration")

    return config
