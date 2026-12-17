"""Initialize and configure the FastAPI application."""

from fastapi import FastAPI

from it_support.api.routes import router as conversation_router
from it_support.config.settings import get_config, get_settings
from it_support.observability.logging import configure_logging


config = get_config()

configure_logging(get_settings())

app = FastAPI(title=config["application"]["name"])

app.include_router(conversation_router)


@app.get("/healthz")
def health_check() -> dict[str, str]:
    """Confirm that the FastAPI application is running."""
    return {"status": "ok"}