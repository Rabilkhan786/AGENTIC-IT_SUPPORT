"""Provide request-level database access and employee authorization."""

from collections.abc import Iterator
from typing import Annotated

import psycopg
from fastapi import Depends, HTTPException
from psycopg import Connection

from it_support.api.schema import TurnRequest
from it_support.config.settings import Settings, get_settings
from it_support.database import connect_database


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
    except psycopg.Error as error:
        raise HTTPException(
            status_code=503,
            detail="Restricted database access is unavailable",
        ) from error

    try:
        yield connection
    finally:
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
        "SELECT set_config('app.employee_id', %s, true)",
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


def get_current_employee_devices(
    employee: Annotated[dict[str, str], Depends(get_current_employee)],
    connection: Annotated[Connection, Depends(get_database_connection)],
) -> list[dict[str, object]]:
    """Retrieve device specifications belonging to the current employee."""
    rows = connection.execute(
        """
        SELECT
            id::text,
            name,
            manufacturer,
            model,
            operating_system,
            os_version,
            processor,
            ram_capacity_mb,
            storage_capacity_gb,
            storage_type,
            system_architecture
        FROM public.devices
        WHERE employee_id = %s
        ORDER BY id
        """,
        (employee["employee_id"],),
    ).fetchall()

    return [
        {
            "device_id": row[0],
            "name": row[1],
            "manufacturer": row[2],
            "model": row[3],
            "operating_system": row[4],
            "os_version": row[5],
            "processor": row[6],
            "ram_capacity_mb": row[7],
            "storage_capacity_gb": row[8],
            "storage_type": row[9],
            "system_architecture": row[10],
        }
        for row in rows
    ]