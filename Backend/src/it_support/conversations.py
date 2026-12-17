import hashlib
import json
import re
from typing import Any, cast
from uuid import UUID, uuid4

from psycopg import Connection
from psycopg.rows import dict_row


class ConversationNotFound(Exception):
    """Raised when a conversation or issue is inaccessible."""


class RequestConflict(Exception):
    """Raised when a request ID is reused with different input."""


SECRET_PATTERNS = (
    re.compile(r"(?i)\b(password|passwd|pwd)(?:\s+is\s*|\s*[:=]\s*)\S+"),
    re.compile(
        r"(?i)\b(otp|one[- ]time code|verification code)"
        r"(?:\s+is\s*|\s*[:=]\s*|\s+)\d{4,8}"
    ),
    re.compile(
        r"(?i)\b(api[_ -]?key|token|secret)"
        r"(?:\s+is\s*|\s*[:=]\s*|\s+)\S+"
    ),
    re.compile(r"(?i)\bbearer\s+[a-z0-9._-]+"),
)


def sanitize_text(text: str) -> str:
    """Redact common credentials before storage."""
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text.strip()


def request_digest(
    operation: str,
    target: str,
    normalized_input: dict[str, Any],
) -> str:
    """Generate a stable digest for request deduplication."""
    payload = {
        "operation": operation,
        "target": target,
        "input": normalized_input,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def create_conversation(
    connection: Connection[Any],
    employee_id: str,
    title: str | None,
) -> UUID:
    """Create a conversation for the current employee."""
    row = connection.execute(
        """
        INSERT INTO public.conversations (employee_id, title)
        VALUES (%s, %s)
        RETURNING id
        """,
        (employee_id, sanitize_text(title) if title else None),
    ).fetchone()

    if row is None:
        raise RuntimeError("Conversation was not created")

    return cast(UUID, row[0])


def list_conversations(
    connection: Connection[Any],
    employee_id: str,
) -> list[dict[str, Any]]:
    """Return conversations owned by the current employee."""
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id, title, archived_at, created_at, updated_at
            FROM public.conversations
            WHERE employee_id = %s
            ORDER BY updated_at DESC, id
            """,
            (employee_id,),
        )
        return cursor.fetchall()


def load_conversation(
    connection: Connection[Any],
    employee_id: str,
    conversation_id: UUID,
) -> dict[str, Any]:
    """Load an owned conversation with issues, turns and messages."""
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id, title, archived_at, created_at, updated_at
            FROM public.conversations
            WHERE id = %s AND employee_id = %s
            """,
            (conversation_id, employee_id),
        )
        conversation = cursor.fetchone()

        if conversation is None:
            raise ConversationNotFound

        cursor.execute(
            """
            SELECT id, kind, summary, status, thread_id,
                   created_at, updated_at
            FROM public.issues
            WHERE conversation_id = %s
            ORDER BY created_at, id
            """,
            (conversation_id,),
        )
        conversation["issues"] = cursor.fetchall()

        cursor.execute(
            """
            SELECT id, request_id, issue_id, status,
                   created_at, updated_at
            FROM public.conversation_turns
            WHERE conversation_id = %s
            ORDER BY created_at, id
            """,
            (conversation_id,),
        )
        turns = cursor.fetchall()

        cursor.execute(
            """
            SELECT m.turn_id, m.speaker, m.body, m.ordinal
            FROM public.messages AS m
            JOIN public.conversation_turns AS t
                ON t.id = m.turn_id
            WHERE t.conversation_id = %s
            ORDER BY m.turn_id, m.ordinal
            """,
            (conversation_id,),
        )

        messages_by_turn: dict[UUID, list[dict[str, Any]]] = {}

        for message in cursor.fetchall():
            turn_id = message.pop("turn_id")
            messages_by_turn.setdefault(turn_id, []).append(message)

        for turn in turns:
            turn["messages"] = messages_by_turn.get(turn["id"], [])

        conversation["turns"] = turns
        return conversation


def submit_turn(
    connection: Connection[Any],
    employee_id: str,
    conversation_id: UUID,
    request_id: str,
    text: str,
    issue_id: UUID | None = None,
) -> dict[str, Any]:
    """Save a sanitized employee message and prevent duplicate requests."""
    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id
            FROM public.conversations
            WHERE id = %s AND employee_id = %s
            """,
            (conversation_id, employee_id),
        )

        if cursor.fetchone() is None:
            raise ConversationNotFound

        if issue_id is not None:
            cursor.execute(
                """
                SELECT id
                FROM public.issues
                WHERE id = %s AND conversation_id = %s
                """,
                (issue_id, conversation_id),
            )

            if cursor.fetchone() is None:
                raise ConversationNotFound

        clean_text = sanitize_text(text)

        if not clean_text:
            raise ValueError("Message cannot be empty")

        digest = request_digest(
            "conversation.turn",
            str(conversation_id),
            {
                "issue_id": str(issue_id) if issue_id else None,
                "text": clean_text,
            },
        )

        turn_id = uuid4()

        cursor.execute(
            """
            INSERT INTO private.request_receipts (
                employee_id, operation, request_id,
                input_digest, state, resource_kind, resource_id
            )
            VALUES (
                %s, 'conversation.turn', %s,
                %s, 'accepted', 'turn', %s
            )
            ON CONFLICT DO NOTHING
            RETURNING resource_id
            """,
            (employee_id, request_id, digest, turn_id),
        )

        if cursor.fetchone() is None:
            cursor.execute(
                """
                SELECT r.input_digest, r.resource_id, t.status
                FROM private.request_receipts AS r
                LEFT JOIN public.conversation_turns AS t
                    ON t.id = r.resource_id
                WHERE r.employee_id = %s
                  AND r.operation = 'conversation.turn'
                  AND r.request_id = %s
                """,
                (employee_id, request_id),
            )
            existing = cursor.fetchone()

            if existing is None:
                raise RuntimeError("Request receipt was not available")

            if existing["input_digest"] != digest:
                raise RequestConflict

            if existing["status"] is None:
                raise RuntimeError("Replayed turn was not available")

            return {
                "turn_id": existing["resource_id"],
                "request_id": request_id,
                "status": existing["status"],
            }

        cursor.execute(
            """
            INSERT INTO public.conversation_turns (
                id, conversation_id, issue_id, request_id, status
            )
            VALUES (%s, %s, %s, %s, 'queued')
            """,
            (turn_id, conversation_id, issue_id, request_id),
        )

        cursor.execute(
            """
            INSERT INTO public.messages (
                turn_id, speaker, body, ordinal
            )
            VALUES (%s, 'employee', %s, 1)
            """,
            (turn_id, clean_text),
        )

        cursor.execute(
            """
            UPDATE public.conversations
            SET updated_at = clock_timestamp()
            WHERE id = %s AND employee_id = %s
            """,
            (conversation_id, employee_id),
        )

        cursor.execute(
            """
            UPDATE private.request_receipts
            SET state = 'committed'
            WHERE employee_id = %s
              AND operation = 'conversation.turn'
              AND request_id = %s
            """,
            (employee_id, request_id),
        )

        return {
            "turn_id": turn_id,
            "request_id": request_id,
            "status": "queued",
        }


def recover_stale_turn(
    connection: Connection[Any],
    turn_id: UUID,
) -> bool:
    """Release an expired running turn for recovery."""
    row = connection.execute(
        """
        UPDATE public.conversation_turns
        SET status = 'queued',
            claim_token = NULL,
            lease_until = NULL
        WHERE id = %s
          AND status = 'running'
          AND lease_until < clock_timestamp()
        RETURNING id
        """,
        (turn_id,),
    ).fetchone()

    return row is not None
