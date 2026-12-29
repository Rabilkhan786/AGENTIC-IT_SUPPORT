"""Define API endpoints for employee conversation management."""

from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from psycopg import Connection
from psycopg.rows import dict_row

from it_support.actions import review_action as review_saved_action
from it_support.api.dependencies import (
    get_current_employee,
    get_current_reviewer,
    get_current_turn_employee,
    get_database_connection,
    get_turn_database_connection,
    get_turn_request,
)
from it_support.api.schema import (
    ActionReviewRequest,
    ActionReviewResponse,
    CitationSourceResponse,
    ConversationCreate,
    ConversationCreated,
    ConversationDetail,
    ConversationSummary,
    HandoffRequest,
    TicketCreateRequest,
    TicketResponse,
    TurnAccepted,
    TurnRequest,
)
from it_support.conversations import (
    ConversationNotFound,
    RequestConflict,
    TurnClaimLost,
    create_conversation,
    get_citation,
    list_conversations,
    load_conversation,
    process_turn,
)
from it_support.rag.retrieval import get_source_chunk
from it_support.tickets import (
    HandoffConflict,
    TicketNotFound,
    create_handoff,
    ensure_ticket,
    get_ticket,
    get_ticket_events,
)

router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
    responses={
        403: {"description": "Employee is unavailable or inactive"},
        503: {"description": "Required backend service is unavailable"},
    },
)

Database = Annotated[Connection, Depends(get_database_connection)]

Employee = Annotated[dict[str, str], Depends(get_current_employee)]

TurnDatabase = Annotated[Connection, Depends(get_turn_database_connection)]

TurnEmployee = Annotated[dict[str, str], Depends(get_current_turn_employee)]

Reviewer = Annotated[dict[str, str], Depends(get_current_reviewer)]

ticket_router = APIRouter(tags=["Tickets"])


@router.post(
    "",
    summary="Create a conversation",
    response_description="Unique identifier of the created conversation",
    response_model=ConversationCreated,
)
def create_conversation_route(
    payload: ConversationCreate,
    employee: Employee,
    connection: Database,
) -> dict[str, UUID]:
    """Start a new IT support conversation for the current employee.

    Returns the conversation ID required to submit messages
    and retrieve conversation history.
    """
    conversation_id = create_conversation(
        connection,
        employee["employee_id"],
        payload.title,
    )

    connection.commit()

    return {"conversation_id": conversation_id}


@router.get(
    "",
    summary="List employee conversations",
    response_description="List of conversations owned by the current employee",
    response_model=list[ConversationSummary],
)
def list_conversations_route(
    employee: Employee,
    connection: Database,
) -> list[dict[str, object]]:
    """Retrieve the current employee's conversations.

    Conversations are ordered by their most recent update.
    Other employees' conversations are not returned.
    """
    return list_conversations(
        connection,
        employee["employee_id"],
    )


@router.get(
    "/{conversation_id}",
    summary="Retrieve conversation history",
    response_description="Conversation details, issues, turns and messages",
    response_model=ConversationDetail,
    responses={
        404: {"description": "Conversation not found or inaccessible"},
    },
)
def get_conversation_route(
    conversation_id: UUID,
    employee: Employee,
    connection: Database,
) -> dict[str, object]:
    """Retrieve the complete history of an employee-owned conversation.

    Includes associated support issues, conversation turns
    and stored messages.
    """
    try:
        return load_conversation(
            connection,
            employee["employee_id"],
            conversation_id,
        )

    except ConversationNotFound as error:
        raise HTTPException(
            status_code=404,
            detail="Conversation was not found",
        ) from error


@router.post(
    "/{conversation_id}/turns",
    summary="Submit an employee message",
    response_description="Accepted conversation turn and its processing status",
    response_model=TurnAccepted,
    responses={
        404: {"description": "Conversation or issue not found"},
        409: {"description": "Request ID was reused with different input"},
    },
)
def submit_turn_route(
    conversation_id: UUID,
    payload: Annotated[TurnRequest, Depends(get_turn_request)],
    employee: TurnEmployee,
    connection: TurnDatabase,
) -> dict[str, object]:
    """Submit a message and save its grounded answer within one turn.

    Provide a unique request ID to prevent duplicate submissions.

    The message is validated and sanitized before the bounded workflow runs.
    Identical retries return the already committed answer.
    """
    try:
        result = process_turn(
            connection,
            employee["employee_id"],
            conversation_id,
            payload.request_id,
            payload.message,
            payload.issue_id,
        )

        connection.commit()

        return result

    except ConversationNotFound as error:
        connection.rollback()

        raise HTTPException(
            status_code=404,
            detail="Conversation or issue was not found",
        ) from error

    except RequestConflict as error:
        connection.rollback()

        raise HTTPException(
            status_code=409,
            detail="Request ID was reused with different input",
        ) from error

    except TurnClaimLost as error:
        connection.rollback()
        raise HTTPException(
            status_code=409,
            detail="Turn processing claim expired; retry the request",
        ) from error

    except ValueError as error:
        connection.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get(
    "/{conversation_id}/citations/{citation_id}",
    summary="Inspect a saved citation source",
    response_model=CitationSourceResponse,
    responses={404: {"description": "Citation or source is unavailable"}},
)
def get_citation_source_route(
    conversation_id: UUID,
    citation_id: UUID,
    employee: Employee,
    connection: Database,
) -> dict[str, object]:
    """Return only an owned citation whose exact active source still verifies."""
    citation = get_citation(
        connection,
        employee["employee_id"],
        conversation_id,
        citation_id,
    )
    if citation is None:
        raise HTTPException(status_code=404, detail="Source unavailable")

    if citation["source_kind"] == "web":
        from it_support.tools import is_allowed_public_url

        if citation["chunk_id"] is not None or not is_allowed_public_url(
            citation["source_url"]
        ):
            raise HTTPException(status_code=404, detail="Source unavailable")
        return {
            "citation_id": citation["id"],
            "source_kind": "web",
            "title": citation["title"],
            "chunk_id": None,
            "source_url": citation["source_url"],
            "anchor": citation["anchor"],
            "page_number": None,
            "content": None,
        }

    if (
        citation["source_kind"] != "kb"
        or not citation["chunk_id"]
        or not citation["content_hash"]
    ):
        raise HTTPException(status_code=404, detail="Source unavailable")

    try:
        document = get_source_chunk(citation["chunk_id"])
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Source unavailable") from error
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail="Citation source service is unavailable",
        ) from error
    if document is None:
        raise HTTPException(status_code=404, detail="Source unavailable")

    metadata = document.metadata
    if (
        metadata.get("file_name") != citation["title"]
        or metadata.get("anchor") != citation["anchor"]
        or metadata.get("page_number") != citation["page_number"]
        or not citation["content_hash"]
        or metadata.get("content_hash") != citation["content_hash"]
    ):
        raise HTTPException(status_code=404, detail="Source unavailable")

    return {
        "citation_id": citation["id"],
        "source_kind": "kb",
        "title": citation["title"],
        "chunk_id": citation["chunk_id"],
        "source_url": None,
        "anchor": citation["anchor"],
        "page_number": citation["page_number"],
        "content": document.page_content,
    }


@ticket_router.get(
    "/tickets/{ticket_id}",
    summary="Retrieve an owned ticket",
    response_model=TicketResponse,
    responses={404: {"description": "Ticket not found or inaccessible"}},
)
def get_ticket_route(
    ticket_id: UUID, employee: Employee, connection: Database
) -> dict[str, object]:
    """Return an employee-owned ticket with its chronological event history."""
    ticket = get_ticket(connection, employee["employee_id"], ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket was not found")
    ticket["events"] = get_ticket_events(connection, employee["employee_id"], ticket_id)
    return ticket


@ticket_router.post(
    "/issues/{issue_id}/tickets",
    summary="Create or retrieve an issue ticket",
    response_model=TicketResponse,
    responses={404: {"description": "Issue not found or inaccessible"}},
)
def create_ticket_route(
    issue_id: UUID,
    payload: TicketCreateRequest,
    employee: Employee,
    connection: Database,
) -> dict[str, object]:
    """Create one owned ticket for an existing issue, or return the existing one."""
    try:
        with (
            connection.transaction(),
            connection.cursor(row_factory=dict_row) as cursor,
        ):
            ticket = ensure_ticket(
                cursor,
                issue_id,
                payload.request_id,
                payload.summary or "IT support issue",
            )
        connection.commit()
    except TicketNotFound as error:
        connection.rollback()
        raise HTTPException(status_code=404, detail="Issue was not found") from error
    ticket["events"] = get_ticket_events(
        connection, employee["employee_id"], ticket["id"]
    )
    return ticket


@ticket_router.post(
    "/handoffs",
    summary="Save a human IT handoff",
    response_model=TicketResponse,
)
def create_handoff_route(
    payload: HandoffRequest,
    employee: Employee,
    connection: Database,
) -> dict[str, object]:
    """Persist a direct owned handoff without requiring an LLM or retrieval provider."""
    try:
        with (
            connection.transaction(),
            connection.cursor(row_factory=dict_row) as cursor,
        ):
            ticket = create_handoff(
                cursor,
                payload.conversation_id,
                payload.request_id,
                payload.summary,
                payload.issue_id,
            )
        connection.commit()
    except HandoffConflict as error:
        connection.rollback()
        raise HTTPException(
            status_code=409, detail="Handoff request ID was reused with different input"
        ) from error
    except TicketNotFound as error:
        connection.rollback()
        raise HTTPException(
            status_code=404, detail="Issue or conversation was not found"
        ) from error
    except psycopg.Error as error:
        connection.rollback()
        raise HTTPException(
            status_code=503, detail="The handoff could not be saved; please retry"
        ) from error
    ticket["events"] = get_ticket_events(
        connection, employee["employee_id"], ticket["id"]
    )
    return ticket


@ticket_router.post(
    "/actions/{action_id}/review",
    summary="Record an independent action review",
    response_model=ActionReviewResponse,
    responses={403: {"description": "Reviewer is not authorized"}},
)
def review_action_route(
    action_id: UUID,
    payload: ActionReviewRequest,
    reviewer: Reviewer,
    connection: Database,
) -> dict[str, object]:
    """Record a server-authenticated reviewer decision and resume the action."""
    try:
        return review_saved_action(
            connection,
            action_id=action_id,
            reviewer_id=UUID(reviewer["employee_id"]),
            proposal_digest_value=payload.proposal_digest,
            decision=payload.decision,
            reason=payload.reason,
        )
    except PermissionError as error:
        connection.rollback()
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ValueError as error:
        connection.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from error
    except psycopg.Error as error:
        connection.rollback()
        raise HTTPException(
            status_code=503,
            detail="The action review could not be saved; please retry",
        ) from error
