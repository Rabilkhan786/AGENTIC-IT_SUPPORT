"""Provide request-level database access and employee authorization."""

import secrets
from collections.abc import Iterator
from typing import Annotated

import psycopg
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Connection

from it_support.api.schema import TurnRequest
from it_support.config.settings import Settings, get_settings
from it_support.database import connect_database

_reviewer_bearer = HTTPBearer(auto_error=False)


def get_current_employee_id(
    settings: Annotated[Settings, Depends(get_settings)],
) -> str:
    """Return the employee identity configured on the backend."""
    if not settings.server_actor_id:
        raise HTTPException(
            status_code=503,
            detail="Server employee identity is not configured",
        )

    return settings.server_actor_id


def get_database_connection(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Iterator[Connection]:
    """Provide a restricted database connection for one API request."""
    if not settings.supabase_db_url:
        raise HTTPException(
            status_code=503,
            detail="Database is not configured",
        )

    try:
        connection = connect_database(settings)
    except (psycopg.Error, ValueError) as error:
        raise HTTPException(
            status_code=503,
            detail="Restricted database access is unavailable",
        ) from error

    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()


def get_turn_request(payload: TurnRequest) -> TurnRequest:
    """Validate a conversation turn before opening its database connection."""
    return payload


def get_turn_database_connection(
    settings: Annotated[Settings, Depends(get_settings)],
    _: Annotated[TurnRequest, Depends(get_turn_request)],
) -> Iterator[Connection]:
    """Provide a database connection after validating the turn request."""
    yield from get_database_connection(settings)


def get_current_employee(
    employee_id: Annotated[str, Depends(get_current_employee_id)],
    connection: Annotated[Connection, Depends(get_database_connection)],
) -> dict[str, str]:
    """Verify the configured employee and establish database identity."""
    connection.execute(
        "SELECT set_config('app.employee_id', %s, false)",
        (employee_id,),
    )

    row = connection.execute(
        """
        SELECT id::text, role, is_active
        FROM public.employees
        WHERE id = %s
        """,
        (employee_id,),
    ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=403,
            detail="Employee was not found",
        )

    if not row[2]:
        raise HTTPException(
            status_code=403,
            detail="Employee is inactive",
        )

    connection.commit()

    return {
        "employee_id": row[0],
        "role": row[1],
    }


def get_current_turn_employee(
    employee_id: Annotated[str, Depends(get_current_employee_id)],
    connection: Annotated[Connection, Depends(get_turn_database_connection)],
) -> dict[str, str]:
    """Verify employee identity after validating the conversation turn."""
    return get_current_employee(employee_id, connection)


def get_current_reviewer(
    settings: Annotated[Settings, Depends(get_settings)],
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_reviewer_bearer)
    ],
    connection: Annotated[Connection, Depends(get_database_connection)],
) -> dict[str, str]:
    """Authenticate the configured development reviewer before setting database identity."""
    if not settings.reviewer_actor_id or not settings.reviewer_auth_token:
        raise HTTPException(
            status_code=503,
            detail="Reviewer authentication is not configured",
        )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Reviewer authentication required")
    if not secrets.compare_digest(
        credentials.credentials, settings.reviewer_auth_token
    ):
        raise HTTPException(status_code=401, detail="Reviewer authentication failed")
    connection.execute(
        "SELECT set_config('app.employee_id', %s, false)",
        (settings.reviewer_actor_id,),
    )
    row = connection.execute(
        """
        SELECT id::text, role, is_active
        FROM public.employees
        WHERE id = %s
        """,
        (settings.reviewer_actor_id,),
    ).fetchone()
    if row is None or row[1] != "reviewer" or not row[2]:
        raise HTTPException(status_code=403, detail="Reviewer is not authorized")
    connection.commit()
    return {"employee_id": row[0], "role": row[1]}
