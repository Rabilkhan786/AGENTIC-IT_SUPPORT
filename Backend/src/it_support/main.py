"""Initialize and configure the FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from it_support.api.routes import router as conversation_router
from it_support.api.routes import ticket_router
from it_support.config.settings import get_config, get_settings
from it_support.observability.logging import configure_logging
from it_support.rag.embeddings import get_dense_embeddings

config = get_config()

configure_logging()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Warm the cached embedding model before serving the first request."""
    get_dense_embeddings()
    yield


app = FastAPI(title=config["application"]["name"], lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[get_settings().frontend_origin],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(conversation_router)
app.include_router(ticket_router)


@app.get("/healthz")
def health_check() -> dict[str, str]:
    """Confirm that the FastAPI application is running."""
    return {"status": "ok"}
