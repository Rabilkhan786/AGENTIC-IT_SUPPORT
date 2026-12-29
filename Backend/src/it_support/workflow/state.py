"""Typed state and structured contracts for the bounded support workflow."""

from typing import Annotated, Any, Literal, TypedDict

from langchain_core.documents import Document
from langgraph.channels import UntrackedValue
from pydantic import BaseModel, Field


class ToolContext(TypedDict, total=False):
    """Trusted per-run values kept outside the checkpointed workflow state."""

    connection: Any
    employee_id: str
    issue_id: Any
    ticket_id: Any
    turn_id: Any
    request_id: str
    limits: dict[str, int]
    investigation_id: Any
    diagnostic_target_ref: str
    diagnostic_reader: Any
    requested_operation: str
    target_scope: str
    mcp_target_ref: str
    mcp_expected_outcome: str


class Citation(TypedDict, total=False):
    """Identify the verified company or public web source supporting an answer."""

    source_kind: Literal["kb", "web"]
    chunk_id: str | None
    source_url: str | None
    file_name: str
    anchor: str | None
    page_number: int | None
    content_hash: str | None


class RelevanceGrade(BaseModel):
    """Structured assessment of whether retrieved passages answer a question."""

    grade: Literal["GOOD", "WEAK"] = Field(
        description="GOOD only when the passages directly support a useful answer"
    )
    supporting_ids: list[str] = Field(
        description="Chunk IDs that directly support the answer"
    )
    missing_facts: list[str] = Field(description="Facts still needed to answer safely")
    conflicting: bool = Field(
        description="Whether the passages contain unresolved conflicting guidance"
    )
    reason_code: str = Field(description="Short reason for the grading decision")


class GroundedAnswer(BaseModel):
    """Structured answer limited to citations supplied in the prompt."""

    answer: str = Field(description="Answer supported only by the supplied passages")
    cited_chunk_ids: list[str] = Field(
        description="Chunk IDs that support the generated answer"
    )


Route = Literal["DIRECT", "CLARIFY", "KNOWLEDGE", "ACTION", "ESCALATE"]
CaseIntent = Literal["none", "incident", "service_request", "status", "handoff"]
RequestedOperation = Literal["none", "mock_unlock"]
TargetScope = Literal["self", "other", "unknown"]


class IntentClassification(BaseModel):
    """Constrain model routing and extract only employee-stated context."""

    route: Route
    case_intent: CaseIntent = Field(
        default="none",
        description="Whether this message concerns a ticketable incident or request",
    )
    requested_operation: RequestedOperation = Field(
        default="none",
        description="The registered operation the employee explicitly requests, if any",
    )
    target_scope: TargetScope = Field(
        default="unknown",
        description="Whether the requested target is the employee, another person, or unclear",
    )
    issue_id: str | None = Field(
        default=None,
        description="One supplied open issue ID, or null for a new/no issue request",
    )
    issue_summary: str | None = Field(
        default=None,
        description="Short summary for a new issue, never a ticket or success claim",
    )
    missing_fact: str | None = Field(
        default=None,
        description="One missing fact that changes the next safe response",
    )
    facts: dict[str, str] = Field(
        default_factory=dict,
        description="Only facts explicitly stated or directly confirmed by the employee",
    )
    corrections: dict[str, str] = Field(
        default_factory=dict,
        description="Explicit replacements for previously recorded employee facts",
    )
    attempt: str | None = Field(
        default=None,
        description="A troubleshooting attempt and outcome explicitly reported by the employee",
    )
    feedback: str | None = Field(
        default=None,
        description="An employee correction or feedback about a recorded fact",
    )
    handoff_requested: bool = Field(
        default=False,
        description="True only for an explicit positive request for human IT help",
    )
    resolution_confirmed: bool = Field(
        default=False,
        description="True only when the employee explicitly confirms the original goal works",
    )
    recurrence: bool = Field(
        default=False,
        description="True only when the same issue returned or the attempted fix failed",
    )


class WorkflowState(TypedDict, total=False):
    """Shared state passed between routing, memory and answer nodes."""

    question: str
    route: Route | None
    issue_id: str | None
    issue_context: str
    action_result: Annotated[dict[str, str], UntrackedValue]
    open_issues: Annotated[list[dict[str, str]], UntrackedValue]
    classification: IntentClassification | None
    passages: Annotated[list[Document], UntrackedValue]
    grade: Literal["GOOD", "WEAK", "ERROR"]
    supporting_ids: list[str]
    missing_facts: list[str]
    reason_code: str
    answer: str
    citations: list[Citation]
    status: Literal["answered", "limited", "error"]


class ActionWorkflowState(TypedDict, total=False):
    """Safe state saved while one action waits for independent review."""

    action_id: str
    thread_id: str
    ticket_id: str
    employee_id: str
    operation: str
    target_ref: str
    arguments: dict[str, str]
    policy_revision: str
    proposal_digest: str
    expires_at: str
    decision: str
    action_status: str
    reason_code: str
