"""Define request and response schemas for conversation APIs."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

# Request schemas


class TurnRequest(BaseModel):
    """Represent an employee message submitted for processing."""

    request_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"\S",
        description="Unique request identifier used to prevent duplicate submissions.",
        examples=["req-001"],
    )

    message: str = Field(
        min_length=1,
        pattern=r"\S",
        description="IT support question or problem reported by the employee.",
        examples=["My VPN is not connecting."],
    )

    issue_id: UUID | None = Field(
        default=None,
        description="Existing support issue identifier, if applicable.",
    )


class ConversationCreate(BaseModel):
    """Represent a request to start a new employee conversation."""

    title: str | None = Field(
        default=None,
        max_length=200,
        description="Optional title for the conversation.",
        examples=["VPN Connection Issue"],
    )


# Response schemas


class ConversationCreated(BaseModel):
    """Return the identifier of a newly created conversation."""

    conversation_id: UUID


class ConversationSummary(BaseModel):
    """Represent a conversation in the employee's conversation list."""

    id: UUID
    title: str | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class IssueResponse(BaseModel):
    """Represent an IT support issue associated with a conversation."""

    id: UUID
    kind: str
    summary: str
    status: str
    thread_id: str
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    """Represent a stored employee or assistant message."""

    speaker: str
    body: str
    ordinal: int
    citations: list["CitationResponse"] = Field(default_factory=list)


class CitationResponse(BaseModel):
    """Represent a citation saved with an assistant message."""

    id: UUID
    ordinal: int
    source_kind: str
    title: str
    chunk_id: str | None
    source_url: str | None
    anchor: str | None
    page_number: int | None


class TurnResponse(BaseModel):
    """Represent a conversation turn and its associated messages."""

    id: UUID
    request_id: str
    issue_id: UUID | None
    status: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageResponse]


class ConversationDetail(ConversationSummary):
    """Represent a complete conversation with issues and message history."""

    issues: list[IssueResponse]
    turns: list[TurnResponse]


class TurnAccepted(BaseModel):
    """Return a saved answer and its citations for a submitted turn."""

    turn_id: UUID
    request_id: str
    status: str
    answer: str | None = None
    citations: list[CitationResponse] = Field(default_factory=list)
    issue_id: UUID | None = None
    ticket_id: UUID | None = None
    ticket_reference: str | None = None
    ticket_status: str | None = None
    handoff_status: str | None = None
    next_step: str | None = None


class TicketEventResponse(BaseModel):
    """Represent one append-only ticket lifecycle event."""

    id: UUID
    ticket_id: UUID
    sequence_no: int
    request_id: str
    event_key: str
    kind: str
    status_after: str
    summary: str | None
    action_id: UUID | None
    created_at: datetime


class TicketResponse(BaseModel):
    """Represent an employee-owned ticket and its saved history."""

    id: UUID
    issue_id: UUID
    reference: str
    summary: str
    category: str | None
    priority: str | None
    status: str
    version: int
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime
    events: list[TicketEventResponse] = Field(default_factory=list)


class TicketCreateRequest(BaseModel):
    """Represent a request to open a ticket for an existing issue."""

    request_id: str = Field(min_length=1, max_length=128, pattern=r"\S")
    summary: str | None = Field(default=None, max_length=1000)


class HandoffRequest(BaseModel):
    """Represent a direct employee request for human IT assistance."""

    conversation_id: UUID
    request_id: str = Field(min_length=1, max_length=128, pattern=r"\S")
    summary: str = Field(min_length=1, max_length=1000)
    issue_id: UUID | None = None


class ActionReviewRequest(BaseModel):
    """Represent the exact proposal digest and independent review decision."""

    proposal_digest: str = Field(min_length=1, max_length=128, pattern=r"\S")
    decision: Literal["approved", "denied", "cancelled", "expired"]
    reason: str | None = Field(default=None, max_length=1000)


class ActionReviewResponse(BaseModel):
    """Return the saved action outcome without exposing private proposal data."""

    action_id: UUID
    status: str
    execution_id: UUID | None = None
    executed: bool


class CitationSourceResponse(BaseModel):
    """Return a validated KB passage or verified public URL for an owned citation."""

    citation_id: UUID
    source_kind: str = "kb"
    title: str
    chunk_id: str | None = None
    source_url: str | None = None
    anchor: str | None = None
    page_number: int | None = None
    content: str | None = None
