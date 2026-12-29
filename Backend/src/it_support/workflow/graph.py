"""Construct and compile the single bounded routed workflow."""

import asyncio
from functools import lru_cache
from typing import Any, cast

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt

from it_support.config.settings import get_config
from it_support.workflow.nodes import (
    clarify_node,
    classify_node,
    direct_node,
    knowledge_node,
    operation_node,
    select_issue_context_node,
)
from it_support.workflow.state import (
    ActionWorkflowState,
    IntentClassification,
    Route,
    ToolContext,
    WorkflowState,
)


def _route_after_classification(state: WorkflowState) -> Route:
    """Select exactly one bounded route after structured classification."""
    return state.get("route") or "CLARIFY"


def _build_workflow(
    checkpointer: Any = None,
    *,
    routing_only: bool = False,
) -> CompiledStateGraph[WorkflowState, Any, WorkflowState, WorkflowState]:
    """Build the bounded Agentic RAG workflow with an optional checkpointer."""
    graph = StateGraph(WorkflowState, context_schema=ToolContext)
    graph.add_node("classify", classify_node)
    graph.add_node("select_issue_context", select_issue_context_node)
    graph.add_node("direct", direct_node)
    graph.add_node("clarify", clarify_node)
    graph.add_node("knowledge", knowledge_node)
    graph.add_node("agent", operation_node)
    graph.add_edge(START, "classify")
    graph.add_edge("classify", "select_issue_context")
    if routing_only:
        graph.add_edge("select_issue_context", END)
    else:
        graph.add_conditional_edges(
            "select_issue_context",
            _route_after_classification,
            {
                "DIRECT": "direct",
                "CLARIFY": "clarify",
                "KNOWLEDGE": "knowledge",
                "ACTION": "agent",
                "ESCALATE": "agent",
            },
        )
    graph.add_edge("direct", END)
    graph.add_edge("clarify", END)
    graph.add_edge("knowledge", END)
    graph.add_edge("agent", END)
    return graph.compile(checkpointer=checkpointer)


@lru_cache(maxsize=1)
def get_workflow() -> CompiledStateGraph[
    WorkflowState, Any, WorkflowState, WorkflowState
]:
    """Build, compile and cache the single non-persistent workflow graph."""
    return _build_workflow()


@lru_cache(maxsize=1)
def get_routing_workflow() -> CompiledStateGraph[
    WorkflowState, Any, WorkflowState, WorkflowState
]:
    """Build and cache the LangGraph routing workflow."""
    return _build_workflow(routing_only=True)


def get_persistent_workflow(
    checkpointer: Any,
) -> CompiledStateGraph[WorkflowState, Any, WorkflowState, WorkflowState]:
    """Compile the same bounded graph with the supplied durable checkpointer."""
    return _build_workflow(checkpointer)


def _await_action_review(state: ActionWorkflowState) -> dict[str, str]:
    """Pause an action thread until the independent review command resumes it."""
    decision = interrupt(
        {
            "action_id": state["action_id"],
            "ticket_id": state["ticket_id"],
            "employee_id": state["employee_id"],
            "operation": state["operation"],
            "target_ref": state["target_ref"],
            "arguments": state.get("arguments", {}),
            "policy_revision": state["policy_revision"],
            "proposal_digest": state["proposal_digest"],
            "expires_at": state["expires_at"],
        }
    )
    return {
        "decision": str(decision),
        "action_status": "reviewed",
        "reason_code": "review_recorded_outside_graph",
    }


def _build_action_workflow(
    checkpointer: Any,
) -> CompiledStateGraph[
    ActionWorkflowState, Any, ActionWorkflowState, ActionWorkflowState
]:
    """Build the minimal action-thread graph used only for pause and resume."""
    graph = StateGraph(ActionWorkflowState)
    graph.add_node("await_review", _await_action_review)
    graph.add_edge(START, "await_review")
    graph.add_edge("await_review", END)
    return graph.compile(checkpointer=checkpointer)


async def pause_action_for_review(
    state: ActionWorkflowState,
    *,
    employee_id: str,
) -> Any:
    """Persist an action proposal and pause its server-owned review thread."""
    from it_support.workflow.memory import get_checkpointer

    async with get_checkpointer(employee_id) as checkpointer:
        workflow = _build_action_workflow(checkpointer)
        return await workflow.ainvoke(
            state,
            config={
                "configurable": {
                    "thread_id": state.get("thread_id", f"action/{state['action_id']}")
                }
            },
        )


async def resume_action_after_review(
    action_id: str,
    employee_id: str,
    decision: str,
    thread_id: str | None = None,
) -> Any:
    """Resume the saved action thread with the already-recorded review decision."""
    from it_support.workflow.memory import get_checkpointer

    if decision not in {"approved", "denied", "cancelled", "expired"}:
        raise ValueError("Invalid review decision")
    async with get_checkpointer(employee_id) as checkpointer:
        workflow = _build_action_workflow(checkpointer)
        return await workflow.ainvoke(
            Command(resume=decision),
            config={"configurable": {"thread_id": thread_id or f"action/{action_id}"}},
        )


async def answer_question_async(
    question: str,
    *,
    thread_id: str,
    employee_id: str,
    issue_context: str = "none",
    open_issues: list[dict[str, str]] | None = None,
    route: Route | None = None,
    classification: IntentClassification | None = None,
    missing_facts: list[str] | None = None,
    issue_id: str | None = None,
    tool_context: ToolContext | None = None,
    trace_config: RunnableConfig | None = None,
) -> WorkflowState:
    """Run the bounded workflow with optional durable and synthetic tracing."""
    from it_support.workflow.memory import checkpointing_enabled, get_checkpointer

    input_state: WorkflowState = {
        "question": question,
        "issue_context": issue_context,
        "open_issues": open_issues or [],
        "route": route,
        "classification": classification,
        "issue_id": issue_id,
        "action_result": {},
        "passages": [],
        "grade": "ERROR",
        "supporting_ids": [],
        "missing_facts": list(missing_facts) if missing_facts else [],
        "reason_code": "",
        "answer": "",
        "citations": [],
        "status": "limited",
    }
    deadline = float(get_config()["phase9"]["max_elapsed_seconds"])
    async with asyncio.timeout(deadline):
        if not checkpointing_enabled() or issue_id is None:
            return cast(
                WorkflowState,
                await get_workflow().ainvoke(
                    input_state,
                    config=trace_config,
                    context=tool_context or {},
                ),
            )

        async with get_checkpointer(employee_id) as checkpointer:
            workflow = get_persistent_workflow(checkpointer)
            invoke_config = cast(
                RunnableConfig,
                {
                    **dict(trace_config or {}),
                    "configurable": {
                        **dict((trace_config or {}).get("configurable", {})),
                        "thread_id": thread_id,
                    },
                },
            )
            return cast(
                WorkflowState,
                await workflow.ainvoke(
                    input_state,
                    config=invoke_config,
                    context=tool_context or {},
                ),
            )
