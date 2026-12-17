"""Define request and response schemas for conversation APIs."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


# Request schemas


class TurnRequest(BaseModel):
    """Represent an employee message submitted for processing."""

    request_id: str = Field(
        min_length=1,
        max_length=128,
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
    """Return the identifier and processing status of a submitted turn."""

    turn_id: UUID
    request_id: str
    status: str