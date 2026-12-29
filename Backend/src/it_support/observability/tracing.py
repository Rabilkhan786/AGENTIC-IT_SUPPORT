"""Opt-in sanitized LangSmith tracing for synthetic evaluation runs."""

from __future__ import annotations

import re
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.tracers import LangChainTracer
from langsmith import Client

from it_support.config.settings import get_settings

_SECRET_RE = re.compile(
    r"(?i)(password|passwd|token|secret|api[_-]?key|authorization|bearer)"
    r"\s*[:=]\s*\S+"
)


def sanitize_trace_text(value: str) -> str:
    """Remove common credential-shaped values before synthetic tracing."""
    return _SECRET_RE.sub(r"\1=[REDACTED]", value)


def build_synthetic_tracer() -> BaseCallbackHandler | None:
    """Build native LangChain tracing only when the approved key is available."""
    settings = get_settings()
    if not settings.langsmith_api_key:
        return None
    return LangChainTracer(
        project_name=settings.langsmith_project,
        client=Client(
            api_key=settings.langsmith_api_key,
            hide_inputs=True,
            hide_outputs=True,
        ),
    )


def synthetic_trace_config(case_id: str) -> dict[str, Any]:
    """Return a callback config containing only a synthetic case identifier."""
    tracer = build_synthetic_tracer()
    return {
        "callbacks": [tracer] if tracer is not None else [],
        "metadata": {"evaluation_case_id": sanitize_trace_text(case_id)},
        "tags": ["synthetic-evaluation"],
    }
