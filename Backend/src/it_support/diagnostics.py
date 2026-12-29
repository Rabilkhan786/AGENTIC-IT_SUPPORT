"""Bounded investigation budget and read-observation persistence."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb


class CapabilityDenied(Exception):
    """Raised when a requested capability is not registered or authorized."""


def bounded_tool_digest(name: str, arguments: dict[str, Any]) -> str:
    """Create a stable key used to avoid repeating an identical diagnostic call."""
    return hashlib.sha256(f"{name}:{sorted(arguments.items())}".encode()).hexdigest()


def start_investigation(
    cursor: Any, *, ticket_id: UUID, limits: dict[str, int]
) -> dict[str, Any]:
    """Create or reuse the one active bounded investigation for a ticket."""
    cursor.execute(
        """
        SELECT * FROM private.investigations
        WHERE ticket_id = %s AND ended_at IS NULL
        FOR UPDATE
        """,
        (ticket_id,),
    )
    current = cursor.fetchone()
    if current is not None:
        return dict(current)
    cursor.execute(
        "SELECT COALESCE(MAX(episode_no), 0) + 1 AS episode_no "
        "FROM private.investigations WHERE ticket_id = %s",
        (ticket_id,),
    )
    episode = cursor.fetchone()
    if episode is None:
        raise RuntimeError("Investigation episode could not be allocated")
    cursor.execute(
        """
        INSERT INTO private.investigations(ticket_id, episode_no, limits)
        VALUES (%s, %s, %s)
        RETURNING *
        """,
        (ticket_id, episode["episode_no"], Jsonb(limits)),
    )
    created = cursor.fetchone()
    if created is None:
        raise RuntimeError("Investigation was not saved")
    return dict(created)


def reserve_diagnostic_step(
    cursor: Any,
    *,
    investigation_id: UUID,
    step_key: str,
    check_name: str,
    target_ref: str,
    input_digest: str,
    retry: bool = False,
) -> dict[str, Any]:
    """Charge a diagnostic call under a row lock before dispatching it."""
    cursor.execute(
        """
        SELECT *,
               EXTRACT(EPOCH FROM (clock_timestamp() - created_at)) * 1000
                   AS elapsed_ms_now
        FROM private.investigations
        WHERE id = %s
        FOR UPDATE
        """,
        (investigation_id,),
    )
    investigation = cursor.fetchone()
    if investigation is None or investigation["ended_at"] is not None:
        raise CapabilityDenied("Investigation is not active")
    elapsed_ms = max(
        int(investigation["elapsed_ms"]),
        int(investigation["elapsed_ms_now"]),
    )
    limits = investigation["limits"]
    elapsed_limit = int(limits.get("max_elapsed_seconds", 0))
    cursor.execute(
        "UPDATE private.investigations SET elapsed_ms = %s WHERE id = %s",
        (elapsed_ms, investigation_id),
    )
    if elapsed_limit > 0 and elapsed_ms >= elapsed_limit * 1000:
        raise CapabilityDenied("Diagnostic time budget is exhausted")
    cursor.execute(
        """
        SELECT * FROM private.diagnostic_steps
        WHERE investigation_id = %s AND step_key = %s
        FOR UPDATE
        """,
        (investigation_id, step_key),
    )
    existing = cursor.fetchone()
    if existing is not None:
        if existing["input_digest"] != input_digest:
            raise CapabilityDenied("Diagnostic step changed after reservation")
        return dict(existing)
    if investigation["calls_used"] >= int(limits.get("max_calls", 0)):
        raise CapabilityDenied("Diagnostic call budget is exhausted")
    if retry and investigation["retries_used"] >= int(limits.get("max_retries", 0)):
        raise CapabilityDenied("Diagnostic retry budget is exhausted")
    if investigation["failures"] >= int(limits.get("max_failures", 0)):
        raise CapabilityDenied("Diagnostic failure budget is exhausted")
    cursor.execute(
        """
        UPDATE private.investigations
        SET calls_used = calls_used + 1,
            retries_used = retries_used + %s
        WHERE id = %s
        """,
        (1 if retry else 0, investigation_id),
    )
    cursor.execute(
        """
        INSERT INTO private.diagnostic_steps(
            investigation_id, step_key, check_name, target_ref, input_digest
        ) VALUES (%s, %s, %s, %s, %s)
        RETURNING *
        """,
        (investigation_id, step_key, check_name, target_ref, input_digest),
    )
    reserved = cursor.fetchone()
    if reserved is None:
        raise RuntimeError("Diagnostic step was not reserved")
    return dict(reserved)


def record_diagnostic_observation(
    cursor: Any,
    *,
    investigation_id: UUID,
    ticket_id: UUID,
    request_id: str,
    step_key: str,
    outcome_code: str,
    finding: dict[str, Any],
) -> dict[str, Any]:
    """Save one bounded observation and append its owned ticket event atomically."""
    cursor.execute(
        "SELECT ticket_id FROM private.investigations WHERE id = %s FOR SHARE",
        (investigation_id,),
    )
    investigation = cursor.fetchone()
    if investigation is None or investigation["ticket_id"] != ticket_id:
        raise CapabilityDenied("Investigation and ticket do not belong together")
    cursor.execute(
        """
        UPDATE private.diagnostic_steps
        SET outcome_code = %s, finding = %s, observed_at = clock_timestamp()
        WHERE investigation_id = %s AND step_key = %s
        RETURNING *
        """,
        (outcome_code, Jsonb(finding), investigation_id, step_key),
    )
    step = cursor.fetchone()
    if step is None:
        raise RuntimeError("Diagnostic step was not reserved")
    from it_support.tickets import transition_ticket

    cursor.execute("SELECT status FROM public.tickets WHERE id = %s", (ticket_id,))
    ticket = cursor.fetchone()
    if ticket is None:
        raise RuntimeError("Diagnostic ticket was not found")
    transition_ticket(
        cursor,
        ticket_id,
        request_id,
        ticket["status"],
        "diagnostic",
        f"Diagnostic {step_key} returned {outcome_code}",
        event_key=f"diagnostic:{investigation_id}:{step_key}",
    )
    return dict(step)


def run_persisted_diagnostic_query(
    cursor: Any,
    *,
    investigation_id: UUID,
    ticket_id: UUID,
    request_id: str,
    step_key: str,
    check_name: str,
    target_ref: str,
    read_fn: Callable[[], dict[str, Any]],
    filters: dict[str, str] | None = None,
    retry: bool = False,
) -> dict[str, Any]:
    """Reserve, run, record or replay one governed read-only observation."""
    reservation = reserve_diagnostic_step(
        cursor,
        investigation_id=investigation_id,
        step_key=step_key,
        check_name=check_name,
        target_ref=target_ref,
        input_digest=bounded_tool_digest(
            check_name, {"target_ref": target_ref, "filters": filters or {}}
        ),
        retry=retry,
    )
    if reservation["observed_at"] is not None:
        return {
            "target_ref": target_ref,
            "check_name": check_name,
            "outcome_code": reservation["outcome_code"],
            "finding": reservation["finding"],
            "replayed": True,
        }
    observation: dict[str, Any]
    try:
        # Keep a failed observation outside the dispatch savepoint so the
        # investigation budget and failure record can still be committed.
        with cursor.connection.transaction():
            observation = {
                "target_ref": target_ref,
                "check_name": check_name,
                "outcome_code": "observed",
                "finding": read_fn(),
            }
    except Exception as error:  # noqa: BLE001
        cursor.execute(
            "UPDATE private.investigations SET failures = failures + 1 WHERE id = %s",
            (investigation_id,),
        )
        record_diagnostic_observation(
            cursor,
            investigation_id=investigation_id,
            ticket_id=ticket_id,
            request_id=request_id,
            step_key=step_key,
            outcome_code="failed",
            finding={"error_code": type(error).__name__},
        )
        return {
            "target_ref": target_ref,
            "check_name": check_name,
            "outcome_code": "failed",
            "finding": {"error_code": type(error).__name__},
        }
    record_diagnostic_observation(
        cursor,
        investigation_id=investigation_id,
        ticket_id=ticket_id,
        request_id=request_id,
        step_key=step_key,
        outcome_code=observation["outcome_code"],
        finding=observation["finding"],
    )
    return observation


def finish_investigation(cursor: Any, *, ticket_id: UUID) -> None:
    """Close an investigation budget so a later reopening starts a new episode."""
    cursor.execute(
        """
        UPDATE private.investigations
        SET ended_at = COALESCE(ended_at, clock_timestamp())
        WHERE ticket_id = %s AND ended_at IS NULL
        """,
        (ticket_id,),
    )
