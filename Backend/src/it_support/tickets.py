"""Persist employee-owned ticket lifecycle and handoff records."""

import json
from collections.abc import Mapping
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from psycopg import Connection
from psycopg.rows import dict_row

TicketStatus = Literal[
    "open",
    "in_progress",
    "waiting_for_employee",
    "pending_approval",
    "escalated",
    "resolved",
    "closed",
    "reopened",
    "cancelled",
]

TicketEventKind = Literal[
    "created",
    "updated",
    "diagnostic",
    "approval",
    "execution",
    "verification",
    "handoff",
    "confirmed",
    "reopened",
    "cancelled",
]

_TRANSITIONS: dict[TicketStatus, set[TicketStatus]] = {
    "open": {
        "in_progress",
        "waiting_for_employee",
        "escalated",
        "resolved",
        "cancelled",
    },
    "in_progress": {
        "waiting_for_employee",
        "pending_approval",
        "escalated",
        "resolved",
        "cancelled",
    },
    "waiting_for_employee": {
        "in_progress",
        "escalated",
        "resolved",
        "cancelled",
    },
    "pending_approval": {"in_progress", "escalated", "cancelled"},
    "escalated": {"reopened", "cancelled"},
    "resolved": {"closed", "reopened"},
    "closed": {"reopened"},
    "reopened": {
        "in_progress",
        "waiting_for_employee",
        "escalated",
        "resolved",
        "cancelled",
    },
    "cancelled": set(),
}


class TicketNotFound(Exception):
    """Raised when an employee cannot access the requested ticket."""


class InvalidTicketTransition(Exception):
    """Raised when a ticket status change is not allowed by Phase 8."""


class HandoffConflict(Exception):
    """Raised when a handoff request ID is reused with different input."""


def _clean(value: str) -> str:
    """Reuse conversation ingress sanitization without creating an import cycle."""
    from it_support.conversations import sanitize_text

    return sanitize_text(value)


def is_handoff_request(message: str) -> bool:
    """Provide a provider-failure fallback only for a complete positive command."""
    normalized = " ".join(message.lower().split()).strip("?.!")
    return normalized in {
        "get me it",
        "please get me it",
        "talk to it",
        "talk to it support",
        "please talk to it",
        "please talk to it support",
        "connect me to it support",
        "please connect me to it support",
        "contact it for me",
        "please contact it for me",
        "i need human it support",
        "i want human it support",
    }


def _ticket_reference() -> str:
    """Generate an opaque server-owned public ticket reference."""
    return f"INC-{uuid4().hex[:12].upper()}"


def issue_status_for_ticket(status: TicketStatus) -> str:
    """Map a ticket status to the existing issue status domain."""
    if status in {"open", "in_progress"}:
        return "open"
    if status in {"waiting_for_employee", "pending_approval", "resolved"}:
        return "waiting"
    if status == "escalated":
        return "escalated"
    if status == "closed":
        return "resolved"
    return status


def validate_ticket_transition(current: TicketStatus, requested: TicketStatus) -> None:
    """Reject an invalid lifecycle change before any ticket or issue write."""
    if requested != current and requested not in _TRANSITIONS[current]:
        raise InvalidTicketTransition(
            f"Cannot move ticket from {current} to {requested}"
        )


def plan_turn_ticket_transition(
    ticket_status: TicketStatus,
    *,
    route: str | None,
    resolution_confirmed: bool,
    recurrence: bool,
) -> tuple[TicketStatus, TicketEventKind, str] | None:
    """Choose the single lifecycle transition implied by a classified turn."""
    if recurrence and ticket_status in {"resolved", "closed"}:
        return (
            "reopened",
            "reopened",
            "Employee reported that the issue returned",
        )
    if route == "ESCALATE":
        if ticket_status in {"resolved", "closed"}:
            return (
                "reopened",
                "reopened",
                "Human assistance requested for the returning issue",
            )
        return ("escalated", "handoff", "Human assistance requested")
    if route == "CLARIFY":
        return (
            "waiting_for_employee",
            "updated",
            "Waiting for the requested issue detail",
        )
    if resolution_confirmed and ticket_status in {
        "open",
        "in_progress",
        "waiting_for_employee",
        "reopened",
        "resolved",
    }:
        return (
            "closed",
            "confirmed",
            "Employee confirmed the original issue now works",
        )
    if route in {"KNOWLEDGE", "ACTION"} and ticket_status in {
        "open",
        "reopened",
        "waiting_for_employee",
    }:
        return ("in_progress", "diagnostic", "Investigation started")
    return None


def sync_ticket_for_turn(
    cursor: Any,
    ticket: Mapping[str, Any],
    request_id: str,
    *,
    route: str | None,
    resolution_confirmed: bool,
    recurrence: bool,
) -> dict[str, Any]:
    """Apply the ticket transition implied by a non-handoff classified turn."""
    planned = plan_turn_ticket_transition(
        cast(TicketStatus, ticket["status"]),
        route=route,
        resolution_confirmed=resolution_confirmed,
        recurrence=recurrence,
    )
    if planned is None:
        return dict(ticket)
    status, kind, summary = planned
    if kind == "confirmed":
        return confirm_ticket(cursor, ticket["id"], request_id, summary)
    return transition_ticket(
        cursor,
        ticket["id"],
        request_id,
        status,
        kind,
        summary,
    )


def ensure_ticket(
    cursor: Any,
    issue_id: UUID,
    request_id: str,
    summary: str,
    *,
    category: str | None = None,
    priority: str | None = None,
) -> dict[str, Any]:
    """Create or lock the one ticket belonging to an owned issue."""
    cursor.execute(
        """
        SELECT i.id, i.summary
        FROM public.issues AS i
        JOIN public.conversations AS c ON c.id = i.conversation_id
        WHERE i.id = %s
          AND c.employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
        FOR UPDATE
        """,
        (issue_id,),
    )
    issue = cursor.fetchone()
    if issue is None:
        raise TicketNotFound

    cursor.execute(
        "SELECT * FROM public.tickets WHERE issue_id = %s FOR UPDATE",
        (issue_id,),
    )
    ticket = cursor.fetchone()
    if ticket is not None:
        return cast(dict[str, Any], ticket)

    clean_summary = _clean(summary or issue["summary"])[:500]
    cursor.execute(
        """
        INSERT INTO public.tickets (
            issue_id, reference, summary, category, priority, status, version
        ) VALUES (%s, %s, %s, %s, %s, 'open', 1)
        RETURNING *
        """,
        (
            issue_id,
            _ticket_reference(),
            clean_summary or "IT support issue",
            category,
            priority,
        ),
    )
    ticket = cursor.fetchone()
    if ticket is None:
        raise RuntimeError("Ticket was not created")
    _append_event(
        cursor,
        ticket,
        request_id,
        "created",
        "open",
        f"Ticket opened for {clean_summary or 'IT support issue'}",
    )
    return cast(dict[str, Any], ticket)


def get_existing_ticket(cursor: Any, issue_id: UUID) -> dict[str, Any] | None:
    """Read an owned ticket without creating one for a status-only request."""
    cursor.execute(
        "SELECT * FROM public.tickets WHERE issue_id = %s FOR UPDATE",
        (issue_id,),
    )
    ticket = cursor.fetchone()
    return cast(dict[str, Any], ticket) if ticket is not None else None


def create_handoff(
    cursor: Any,
    conversation_id: UUID,
    request_id: str,
    summary: str,
    issue_id: UUID | None = None,
) -> dict[str, Any]:
    """Persist one idempotent handoff on an existing or newly created issue."""
    from it_support.conversations import request_digest

    clean_summary = _clean(summary)
    digest = request_digest(
        "ticket.handoff",
        str(conversation_id),
        {"issue_id": str(issue_id) if issue_id else None, "summary": clean_summary},
    )
    cursor.execute(
        """
        SELECT id FROM public.conversations
        WHERE id = %s
          AND employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
        FOR UPDATE
        """,
        (conversation_id,),
    )
    if cursor.fetchone() is None:
        raise TicketNotFound
    claim_id = uuid4()
    cursor.execute(
        """
        INSERT INTO private.request_receipts (
            employee_id, operation, request_id, input_digest, state,
            resource_kind, resource_id
        ) VALUES (
            nullif(current_setting('app.employee_id', true), '')::uuid,
            'ticket.handoff', %s, %s, 'accepted', 'ticket_handoff', %s
        )
        ON CONFLICT DO NOTHING
        RETURNING resource_id
        """,
        (request_id, digest, claim_id),
    )
    receipt = cursor.fetchone()
    if receipt is None:
        cursor.execute(
            """
            SELECT input_digest, resource_id
            FROM private.request_receipts
            WHERE employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
              AND operation = 'ticket.handoff' AND request_id = %s
            """,
            (request_id,),
        )
        existing = cursor.fetchone()
        if existing is None:
            raise RuntimeError("Handoff receipt was not available")
        if existing["input_digest"] != digest:
            raise HandoffConflict
        cursor.execute(
            "SELECT * FROM public.tickets WHERE id = %s FOR UPDATE",
            (existing["resource_id"],),
        )
        existing_ticket = cursor.fetchone()
        if existing_ticket is None:
            raise RuntimeError("Saved handoff ticket was not available")
        return cast(dict[str, Any], existing_ticket)

    if issue_id is None:
        cursor.execute(
            """
            INSERT INTO public.issues (conversation_id, kind, summary, status, thread_id)
            VALUES (%s, 'troubleshooting', %s, 'open', %s)
            RETURNING id
            """,
            (
                conversation_id,
                clean_summary[:200] or "IT support handoff",
                str(uuid4()),
            ),
        )
        issue = cursor.fetchone()
        if issue is None:
            raise RuntimeError("Handoff issue was not created")
        issue_id = issue["id"]
    else:
        cursor.execute(
            """
            SELECT id FROM public.issues
            WHERE id = %s AND conversation_id = %s
            FOR UPDATE
            """,
            (issue_id, conversation_id),
        )
        if cursor.fetchone() is None:
            raise TicketNotFound

    ticket = ensure_ticket(cursor, issue_id, request_id, clean_summary)
    if ticket["status"] in {"resolved", "closed"}:
        ticket = transition_ticket(
            cursor,
            ticket["id"],
            request_id,
            "reopened",
            "reopened",
            "Human assistance requested for the returning issue",
        )
    handoff_summary = build_handoff_summary(cursor, ticket)
    ticket = transition_ticket(
        cursor,
        ticket["id"],
        request_id,
        "escalated",
        "handoff",
        json.dumps(handoff_summary, sort_keys=True),
    )
    cursor.execute(
        """
        UPDATE private.request_receipts
        SET state = 'committed', resource_kind = 'ticket', resource_id = %s
        WHERE employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
          AND operation = 'ticket.handoff' AND request_id = %s
        """,
        (ticket["id"], request_id),
    )
    return ticket


def _append_event(
    cursor: Any,
    ticket: Mapping[str, Any],
    request_id: str,
    kind: TicketEventKind,
    status_after: TicketStatus,
    summary: str | None,
    *,
    event_key: str | None = None,
    action_id: UUID | None = None,
) -> None:
    """Append one idempotent ticket event using the ticket version sequence."""
    cursor.execute(
        """
        INSERT INTO public.ticket_events (
            ticket_id, sequence_no, request_id, event_key, kind,
            status_after, summary, action_id
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (ticket_id, event_key) DO NOTHING
        """,
        (
            ticket["id"],
            ticket["version"],
            request_id,
            event_key or f"{kind}:{request_id}",
            kind,
            status_after,
            _clean(summary)[:1000] if summary else None,
            action_id,
        ),
    )


def transition_ticket(
    cursor: Any,
    ticket_id: UUID,
    request_id: str,
    status: TicketStatus,
    kind: TicketEventKind,
    summary: str | None = None,
    *,
    event_key: str | None = None,
    action_id: UUID | None = None,
) -> dict[str, Any]:
    """Apply one validated ticket transition and synchronized issue projection."""
    cursor.execute(
        """
        SELECT t.*
        FROM public.tickets AS t
        JOIN public.issues AS i ON i.id = t.issue_id
        JOIN public.conversations AS c ON c.id = i.conversation_id
        WHERE t.id = %s
          AND c.employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
        FOR UPDATE
        """,
        (ticket_id,),
    )
    ticket = cursor.fetchone()
    if ticket is None:
        raise TicketNotFound

    cursor.execute(
        """
        SELECT 1 FROM public.ticket_events
        WHERE ticket_id = %s AND event_key = %s
        """,
        (ticket_id, event_key or f"{kind}:{request_id}"),
    )
    if cursor.fetchone() is not None:
        return cast(dict[str, Any], ticket)

    current = ticket["status"]
    validate_ticket_transition(current, status)

    next_version = ticket["version"] + 1
    resolved_at = "clock_timestamp()" if status == "closed" else "NULL"
    if status == "reopened":
        resolved_at = "NULL"
    cursor.execute(
        f"""
        UPDATE public.tickets
        SET status = %s, version = %s, resolved_at = {resolved_at}
        WHERE id = %s
        RETURNING *
        """,
        (status, next_version, ticket_id),
    )
    updated = cursor.fetchone()
    if updated is None:
        raise RuntimeError("Ticket transition was not saved")
    _append_event(
        cursor,
        updated,
        request_id,
        kind,
        status,
        summary,
        event_key=event_key,
        action_id=action_id,
    )
    cursor.execute(
        """
        UPDATE public.issues
        SET status = %s,
            resolved_at = CASE
                WHEN %s = 'closed' THEN clock_timestamp()
                WHEN %s = 'reopened' THEN NULL
                ELSE resolved_at
            END
        WHERE id = %s
        """,
        (issue_status_for_ticket(status), status, status, updated["issue_id"]),
    )
    return cast(dict[str, Any], updated)


def confirm_ticket(
    cursor: Any, ticket_id: UUID, request_id: str, summary: str
) -> dict[str, Any]:
    """Record verified resolution and employee confirmation before closing a ticket."""
    transition_ticket(
        cursor, ticket_id, request_id, "resolved", "verification", summary
    )
    return transition_ticket(
        cursor,
        ticket_id,
        request_id,
        "closed",
        "confirmed",
        "Employee confirmed the issue is resolved",
        event_key=f"confirmed:{request_id}",
    )


def get_ticket(
    connection: Connection[Any], employee_id: str, ticket_id: UUID
) -> dict[str, Any] | None:
    """Return one employee-owned ticket without exposing another case."""
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT t.*
            FROM public.tickets AS t
            JOIN public.issues AS i ON i.id = t.issue_id
            JOIN public.conversations AS c ON c.id = i.conversation_id
            WHERE t.id = %s AND c.employee_id = %s
            """,
            (ticket_id, employee_id),
        )
        return cursor.fetchone()


def get_ticket_events(
    connection: Connection[Any], employee_id: str, ticket_id: UUID
) -> list[dict[str, Any]]:
    """Return the chronological event history for one employee-owned ticket."""
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT e.*
            FROM public.ticket_events AS e
            JOIN public.tickets AS t ON t.id = e.ticket_id
            JOIN public.issues AS i ON i.id = t.issue_id
            JOIN public.conversations AS c ON c.id = i.conversation_id
            WHERE e.ticket_id = %s AND c.employee_id = %s
            ORDER BY e.sequence_no, e.id
            """,
            (ticket_id, employee_id),
        )
        return cursor.fetchall()


def build_handoff_summary(cursor: Any, ticket: Mapping[str, Any]) -> dict[str, Any]:
    """Build a sanitized handoff from the owned issue rather than raw chat history."""
    cursor.execute(
        """
        SELECT summary, confirmed_facts, pending_field
        FROM public.issues
        WHERE id = %s
        """,
        (ticket["issue_id"],),
    )
    issue = cursor.fetchone()
    facts = issue["confirmed_facts"] if issue else {}
    facts = facts if isinstance(facts, dict) else {}
    return {
        "ticket_reference": ticket["reference"],
        "category": ticket.get("category"),
        "summary": _clean(str(issue["summary"] if issue else ticket["summary"])),
        "confirmed_facts": facts.get("facts", {}),
        "attempts": facts.get("attempts", []),
        "missing_information": [issue["pending_field"]]
        if issue and issue["pending_field"]
        else [],
        "next_action": "Human investigation required",
        "status": "escalated",
    }
