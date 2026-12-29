"""Send one sanitized, provider-free workflow trace to LangSmith."""

from __future__ import annotations

import asyncio

from it_support.observability.tracing import (
    synthetic_trace_config,
)
from it_support.workflow.graph import answer_question_async
from it_support.workflow.state import IntentClassification


async def main() -> None:
    """Trace a direct synthetic route without employee data or provider calls."""
    trace_config = synthetic_trace_config("DIR-01")
    if not trace_config["callbacks"]:
        print({"status": "blocked", "reason": "LANGSMITH_API_KEY unavailable"})
        return
    result = await answer_question_async(
        "Synthetic greeting for observability verification.",
        thread_id="synthetic-trace",
        employee_id="synthetic-evaluation",
        route="DIRECT",
        classification=IntentClassification(route="DIRECT"),
        trace_config=trace_config,
    )
    print(
        {
            "status": "traced",
            "route": result.get("route"),
            "result_status": result.get("status"),
            "trace_tags": ["synthetic-evaluation"],
        }
    )


if __name__ == "__main__":
    asyncio.run(main())
