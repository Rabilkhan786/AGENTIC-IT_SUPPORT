"""Define API endpoints for employee conversation management."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from psycopg import Connection

from it_support.api.dependencies import (
    get_current_employee,
    get_current_turn_employee,
    get_database_connection,
    get_turn_database_connection,
    get_turn_request,
)
from it_support.api.schema import (
    ConversationCreate,
    ConversationCreated,
    ConversationDetail,
    ConversationSummary,
    TurnAccepted,
    TurnRequest,
)
from it_support.conversations import (
    ConversationNotFound,
    RequestConflict,
    create_conversation,
    list_conversations,
    load_conversation,
    submit_turn,
)


router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
    responses={
        403: {"description": "Employee is unavailable or inactive"},
        503: {"description": "Required backend service is unavailable"},
    },
)

Database = Annotated[
    Connection, Depends(get_database_connection)
]

Employee = Annotated[
    dict[str, str], Depends(get_current_employee)
]

TurnDatabase = Annotated[
    Connection, Depends(get_turn_database_connection)
]

TurnEmployee = Annotated[
    dict[str, str], Depends(get_current_turn_employee)
]


@router.post(
    "",
    summary="Create a conversation",
    response_description="Unique identifier of the created conversation",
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
    responses={
        404: {
            "description": "Conversation or issue not found"
        },
        409: {
            "description": "Request ID was reused with different input"
        },
    },
)
def submit_turn_route(
    conversation_id: UUID,
    payload: Annotated[TurnRequest, Depends(get_turn_request)],
    employee: TurnEmployee,
    connection: TurnDatabase,
) -> dict[str, object]:
    """Submit a message within an existing IT support conversation.

    Provide a unique request ID to prevent duplicate submissions.

    The message is validated, sanitized and stored in PostgreSQL.
    A new turn is marked as queued for subsequent agent processing.
    """
    try:
        result = submit_turn(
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