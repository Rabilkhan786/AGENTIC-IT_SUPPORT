import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any, cast
from uuid import UUID, uuid4

from psycopg import Connection
from psycopg.rows import dict_row

from it_support.rag.retrieval import get_source_chunks, reuse_source_verification


class ConversationNotFound(Exception):
    """Raised when a conversation or issue is inaccessible."""


class RequestConflict(Exception):
    """Raised when a request ID is reused with different input."""


class TurnClaimLost(Exception):
    """Raised when a turn claim expires or is replaced before finalization."""


SECRET_PATTERNS = (
    re.compile(
        r"(?i)\b(password|passwd|pwd)(?:\s+is\s*|\s*[:=]\s*)"
        r"(?:\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\r\n,;]+)"
    ),
    re.compile(
        r"(?i)\b(otp|one[- ]time code|verification code)"
        r"(?:\s+is\s*|\s*[:=]\s*|\s+)"
        r"(?:\"\d{4,8}\"|'\d{4,8}'|\d{4,8})"
    ),
    re.compile(
        r"(?i)\b(api[_ -]?key|token|secret)(?:\s+is\s*|\s*[:=]\s*)"
        r"(?:\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\r\n,;]+)"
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
            SELECT m.id, m.turn_id, m.speaker, m.body, m.ordinal,
                   COALESCE(
                       jsonb_agg(
                           jsonb_build_object(
                               'id', c.id,
                               'ordinal', c.ordinal,
                               'source_kind', c.source_kind,
                               'title', c.title,
                               'chunk_id', c.chunk_id,
                               'source_url', c.source_url,
                               'anchor', c.anchor,
                               'page_number', c.page_number,
                               'content_hash', c.content_hash
                           ) ORDER BY c.ordinal, c.id
                       ) FILTER (WHERE c.id IS NOT NULL),
                       '[]'::jsonb
                   ) AS citations
            FROM public.messages AS m
            JOIN public.conversation_turns AS t
                ON t.id = m.turn_id
            LEFT JOIN public.citations AS c
                ON c.message_id = m.id
            WHERE t.conversation_id = %s
            GROUP BY m.id, m.turn_id, m.speaker, m.body, m.ordinal
            ORDER BY m.turn_id, m.ordinal
            """,
            (conversation_id,),
        )

        messages_by_turn: dict[UUID, list[dict[str, Any]]] = {}

        for message in cursor.fetchall():
            turn_id = message.pop("turn_id")
            message.pop("id")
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


def _saved_turn_result(
    cursor: Any,
    turn_id: UUID,
    request_id: str,
) -> dict[str, Any]:
    """Read the committed answer so an identical request never calls the model twice."""
    cursor.execute(
        """
        SELECT t.status, t.response_snapshot, t.issue_id,
               tk.id AS ticket_id, tk.reference AS ticket_reference,
               tk.status AS ticket_status
        FROM public.conversation_turns AS t
        LEFT JOIN public.tickets AS tk ON tk.issue_id = t.issue_id
        WHERE t.id = %s
        """,
        (turn_id,),
    )
    turn = cursor.fetchone()
    if turn is None:
        raise RuntimeError("Saved turn was not available")

    cursor.execute(
        """
        SELECT m.id, m.body
        FROM public.messages AS m
        WHERE m.turn_id = %s AND m.speaker = 'assistant'
        ORDER BY m.ordinal DESC
        LIMIT 1
        """,
        (turn_id,),
    )
    assistant = cursor.fetchone()
    answer = assistant["body"] if assistant else None
    citations: list[dict[str, Any]] = []
    if assistant:
        cursor.execute(
            """
            SELECT id, ordinal, source_kind, title, chunk_id,
                   source_url, anchor, page_number, content_hash
            FROM public.citations
            WHERE message_id = %s
            ORDER BY ordinal, id
            """,
            (assistant["id"],),
        )
        citations = cursor.fetchall()

    snapshot = turn["response_snapshot"]
    if isinstance(snapshot, dict) and isinstance(snapshot.get("answer"), str):
        answer = snapshot["answer"]
    handoff_status = (
        snapshot.get("handoff_status") if isinstance(snapshot, dict) else None
    )
    next_step = snapshot.get("next_step") if isinstance(snapshot, dict) else None

    return {
        "turn_id": turn_id,
        "request_id": request_id,
        "status": turn["status"],
        "answer": answer,
        "citations": citations,
        "issue_id": turn["issue_id"],
        "ticket_id": turn["ticket_id"],
        "ticket_reference": turn["ticket_reference"],
        "ticket_status": turn["ticket_status"],
        "handoff_status": handoff_status,
        "next_step": next_step,
    }


def get_citation(
    connection: Connection[Any],
    employee_id: str,
    conversation_id: UUID,
    citation_id: UUID,
) -> dict[str, Any] | None:
    """Return an owned citation reference without exposing another conversation."""
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT c.id, c.source_kind, c.title, c.chunk_id,
                   c.source_url, c.anchor, c.page_number, c.content_hash
            FROM public.citations AS c
            JOIN public.messages AS m ON m.id = c.message_id
            JOIN public.conversation_turns AS t ON t.id = m.turn_id
            JOIN public.conversations AS v ON v.id = t.conversation_id
            WHERE c.id = %s
              AND t.conversation_id = %s
              AND v.employee_id = %s
            """,
            (citation_id, conversation_id, employee_id),
        )
        return cursor.fetchone()


def _verify_citations(
    citations: Any,
) -> tuple[list[dict[str, Any]], bool]:
    """Recheck KB chunks against hashes and web citations against domain policy."""
    if not citations:
        return [], True
    if not isinstance(citations, list):
        return [], False

    from it_support.tools import is_allowed_public_url

    kb_chunk_ids: list[str] = []
    for citation in citations:
        if not isinstance(citation, dict):
            return [], False
        source_kind = citation.get("source_kind", "kb")
        if source_kind == "web":
            source_url = citation.get("source_url")
            title = citation.get("file_name") or citation.get("title")
            if (
                citation.get("chunk_id") is not None
                or citation.get("content_hash") is not None
                or not isinstance(title, str)
                or not title.strip()
                or not is_allowed_public_url(source_url)
            ):
                return [], False
        elif source_kind == "kb":
            chunk_id = citation.get("chunk_id")
            if not isinstance(chunk_id, str) or not chunk_id:
                return [], False
            kb_chunk_ids.append(chunk_id)
        else:
            return [], False

    sources: dict[str, Any] = {}
    if kb_chunk_ids:
        try:
            sources = get_source_chunks(kb_chunk_ids, use_cache=False)
        except Exception:  # noqa: BLE001
            return [], False

    verified: list[dict[str, Any]] = []
    for citation in citations:
        source_kind = citation.get("source_kind", "kb")
        if source_kind == "web":
            verified.append(
                {
                    **citation,
                    "source_kind": "web",
                    "chunk_id": None,
                    "source_url": str(citation["source_url"]).strip(),
                    "file_name": str(
                        citation.get("file_name") or citation.get("title")
                    ).strip(),
                    "anchor": citation.get("anchor"),
                    "page_number": None,
                    "content_hash": None,
                }
            )
            continue

        chunk_id = str(citation["chunk_id"])
        source = sources.get(chunk_id)
        if source is None:
            return [], False

        metadata = source.metadata
        if (
            metadata.get("file_name") != citation.get("file_name")
            or metadata.get("anchor") != citation.get("anchor")
            or metadata.get("page_number") != citation.get("page_number")
        ):
            return [], False

        content_hash = metadata.get("content_hash")
        if (
            not isinstance(content_hash, str)
            or citation.get("content_hash") != content_hash
        ):
            return [], False

        verified.append({**citation, "source_kind": "kb"})

    return verified, True


def _load_issue_context(
    connection: Connection[Any],
    employee_id: str,
    conversation_id: UUID,
    issue_id: UUID | None,
) -> tuple[str, list[dict[str, str]], str | None]:
    """Load only owned, bounded issue context for routing and checkpoint binding."""
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT i.id, i.summary, i.status, i.confirmed_facts,
                   i.pending_field, i.thread_id
            FROM public.issues AS i
            JOIN public.conversations AS c ON c.id = i.conversation_id
            WHERE c.id = %s AND c.employee_id = %s
              AND (%s::uuid IS NULL OR i.id = %s::uuid)
              AND i.status <> 'cancelled'
            ORDER BY i.updated_at DESC, i.id
            LIMIT 10
            """,
            (conversation_id, employee_id, issue_id, issue_id),
        )
        rows = cursor.fetchall()

    open_issues = []
    for row in rows:
        facts = row["confirmed_facts"]
        open_issues.append(
            {
                "id": str(row["id"]),
                "summary": row["summary"],
                "status": row["status"],
                "context": json.dumps(
                    {
                        "issue_id": str(row["id"]),
                        "summary": row["summary"],
                        "status": row["status"],
                        "facts": facts if isinstance(facts, dict) else {},
                        "pending_field": row["pending_field"],
                    },
                    sort_keys=True,
                ),
            }
        )
    selected = next((row for row in rows if row["id"] == issue_id), None)
    if selected is None:
        return "none", open_issues, None

    facts = selected["confirmed_facts"]
    context = json.dumps(
        {
            "issue_id": str(selected["id"]),
            "summary": selected["summary"],
            "status": selected["status"],
            "facts": facts if isinstance(facts, dict) else {},
            "pending_field": selected["pending_field"],
        },
        sort_keys=True,
    )
    return context, open_issues, selected["thread_id"]


def _normalize_routing_issue(routing: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Validate a model-selected issue before it can affect persistence."""
    selected_issue = routing.get("issue_id")
    if selected_issue is None:
        return routing, False
    try:
        normalized = str(UUID(str(selected_issue)))
    except (AttributeError, TypeError, ValueError):
        return (
            {
                **routing,
                "route": "CLARIFY",
                "case_intent": "none",
                "classification": None,
                "issue_id": None,
                "missing_facts": ["which existing issue needs help"],
            },
            True,
        )
    return {**routing, "issue_id": normalized}, False


def _select_status_issue(
    open_issues: list[dict[str, str]],
) -> tuple[str | None, bool]:
    """Select the only owned non-cancelled issue for a status request."""
    candidates = [issue for issue in open_issues if issue["status"] != "cancelled"]
    if len(candidates) == 1:
        return candidates[0]["id"], False
    return None, len(candidates) > 1


def _is_issue_follow_up(message: str) -> bool:
    """Recognize plain-language signals that a message continues one issue."""
    normalized = message.lower()
    return any(
        phrase in normalized
        for phrase in (
            "still",
            "again",
            "same problem",
            "same issue",
            "not fixed",
            "doesn't work",
            "does not work",
            "already",
            "no change",
            "continues",
            "tried",
            "remains",
        )
    )


def _explicit_fact_corrections(
    stored_facts: dict[str, Any], feedback: Any
) -> dict[str, str]:
    """Extract only explicit replacements of an already-recorded fact value."""
    if not isinstance(feedback, str) or not feedback.strip():
        return {}

    corrections: dict[str, str] = {}
    for key, current in stored_facts.items():
        if not isinstance(current, str) or not current.strip():
            continue
        pattern = (
            r"(?is)\b(?:is|runs|has)\s+([^,.;]+?)\s*,?\s+not\s+"
            rf"{re.escape(current)}\b"
        )
        match = re.search(pattern, feedback)
        if match:
            corrections[str(key)] = match.group(1).strip()
    return corrections


def _persist_issue_context(
    cursor: Any,
    conversation_id: UUID,
    message: str,
    result: Mapping[str, Any],
    thread_id: str,
) -> tuple[UUID | None, str | None]:
    """Create or update one issue using only structured employee context."""
    from it_support.tickets import (
        plan_turn_ticket_transition,
        validate_ticket_transition,
    )

    route = result.get("route")
    classification = result.get("classification")
    selected_issue = result.get("issue_id")
    issue_summary = result.get("issue_summary") or getattr(
        classification, "issue_summary", None
    )
    case_intent = result.get("case_intent") or getattr(
        classification, "case_intent", "none"
    )

    if selected_issue is not None:
        selected_issue = UUID(str(selected_issue))

    ticketable = route in {"ACTION", "ESCALATE"} or (
        route != "CLARIFY" and case_intent in {"incident", "service_request", "handoff"}
    )
    if selected_issue is None and not ticketable:
        return None, None
    if selected_issue is None and not issue_summary:
        issue_summary = message

    cursor.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
        (str(conversation_id),),
    )
    if selected_issue is None:
        summary = sanitize_text(issue_summary or message)[:200]
        cursor.execute(
            """
            SELECT id, thread_id
            FROM public.issues
            WHERE conversation_id = %s
              AND status <> 'cancelled'
              AND lower(summary) = lower(%s)
            ORDER BY updated_at DESC, id
            LIMIT 1
            FOR UPDATE
            """,
            (conversation_id, summary),
        )
        existing = cursor.fetchone()
        if existing is not None:
            selected_issue = existing["id"]
            thread_id = str(existing["thread_id"])
        else:
            cursor.execute(
                """
                INSERT INTO public.issues (
                    conversation_id, kind, summary, status, thread_id
                ) VALUES (%s, %s, %s, 'open', %s)
                RETURNING id
                """,
                (
                    conversation_id,
                    "action"
                    if route == "ACTION" or case_intent == "service_request"
                    else "troubleshooting",
                    summary or "IT support issue",
                    thread_id,
                ),
            )
            row = cursor.fetchone()
            if row is None:
                raise RuntimeError("Issue was not created")
            selected_issue = row["id"]

    cursor.execute(
        """
        SELECT i.confirmed_facts, i.thread_id, i.status
        FROM public.issues AS i
        JOIN public.conversations AS c ON c.id = i.conversation_id
        WHERE i.id = %s AND i.conversation_id = %s
          AND c.employee_id = nullif(current_setting('app.employee_id', true), '')::uuid
        FOR UPDATE OF i, c
        """,
        (selected_issue, conversation_id),
    )
    row = cursor.fetchone()
    if row is None:
        raise ConversationNotFound

    cursor.execute(
        "SELECT status FROM public.tickets WHERE issue_id = %s FOR UPDATE",
        (selected_issue,),
    )
    ticket = cursor.fetchone()
    ticket_status = ticket["status"] if ticket is not None else None
    if ticket_status is not None:
        planned = plan_turn_ticket_transition(
            ticket_status,
            route=route,
            resolution_confirmed=bool(
                getattr(classification, "resolution_confirmed", False)
            ),
            recurrence=bool(getattr(classification, "recurrence", False)),
        )
        if planned is not None:
            target_status = (
                ("closed" if ticket_status == "resolved" else "resolved")
                if planned[1] == "confirmed"
                else planned[0]
            )
            validate_ticket_transition(ticket_status, target_status)

    facts = row["confirmed_facts"] if isinstance(row["confirmed_facts"], dict) else {}
    reported_facts = getattr(classification, "facts", {}) or {}
    corrections = getattr(classification, "corrections", {}) or {}
    stored_facts = facts.get("facts", {})
    if not isinstance(stored_facts, dict):
        stored_facts = {}
    stored_facts.update(
        {
            str(key): sanitize_text(str(value))[:500]
            for key, value in reported_facts.items()
        }
    )
    stored_facts.update(
        {
            str(key): sanitize_text(str(value))[:500]
            for key, value in corrections.items()
        }
    )
    for correction_text in (message, getattr(classification, "feedback", None)):
        stored_facts.update(
            {
                key: sanitize_text(value)[:500]
                for key, value in _explicit_fact_corrections(
                    stored_facts, correction_text
                ).items()
            }
        )
    attempts = facts.get("attempts", [])
    if not isinstance(attempts, list):
        attempts = []
    attempt = getattr(classification, "attempt", None)
    if attempt:
        attempts = [*attempts[-9:], sanitize_text(attempt)[:500]]
    feedback = facts.get("feedback", [])
    if not isinstance(feedback, list):
        feedback = []
    correction = getattr(classification, "feedback", None)
    if correction:
        feedback = [*feedback[-9:], sanitize_text(correction)[:500]]
    updated_facts = {
        **facts,
        "facts": stored_facts,
        "attempts": attempts,
        "feedback": feedback,
    }
    missing_facts = result.get("missing_facts") or []
    pending = missing_facts[0] if missing_facts else None
    if ticket_status is not None:
        from it_support.tickets import issue_status_for_ticket

        status = issue_status_for_ticket(ticket_status)
    else:
        status = (
            row["status"]
            if case_intent in {"none", "status"}
            else ("waiting" if route == "CLARIFY" else "open")
        )
    cursor.execute(
        """
        UPDATE public.issues
        SET confirmed_facts = %s::jsonb, pending_field = %s, status = %s
        WHERE id = %s AND conversation_id = %s
        """,
        (json.dumps(updated_facts), pending, status, selected_issue, conversation_id),
    )
    return selected_issue, str(row["thread_id"])


def process_turn(
    connection: Connection[Any],
    employee_id: str,
    conversation_id: UUID,
    request_id: str,
    text: str,
    issue_id: UUID | None = None,
) -> dict[str, Any]:
    """Save, claim and complete one turn without holding a transaction during AI work."""
    queued = submit_turn(
        connection,
        employee_id,
        conversation_id,
        request_id,
        text,
        issue_id,
    )
    turn_id = queued["turn_id"]

    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT status, claim_token, lease_until, issue_id
            FROM public.conversation_turns
            WHERE id = %s
            """,
            (turn_id,),
        )
        turn = cursor.fetchone()
        if turn is None:
            raise RuntimeError("Turn was not available")
        if turn["status"] in {
            "answered",
            "completed",
            "failed",
            "needs_input",
            "escalated",
            "pending_approval",
            "pending_execution",
            "pending_verification",
        }:
            return _saved_turn_result(cursor, turn_id, request_id)
        if turn["status"] == "running":
            cursor.execute(
                "SELECT clock_timestamp() < %s AS active",
                (turn["lease_until"],),
            )
            active = cursor.fetchone()
            if active is not None and active["active"]:
                return {
                    "turn_id": turn_id,
                    "request_id": request_id,
                    "status": "running",
                }

        bound_issue_id = issue_id or turn["issue_id"]

        claim_token = uuid4()
        cursor.execute(
            """
            UPDATE public.conversation_turns
            SET status = 'running', claim_token = %s,
                lease_until = clock_timestamp() + interval '5 minutes'
            WHERE id = %s
              AND (
                  status = 'queued'
                  OR (status = 'running' AND lease_until < clock_timestamp())
              )
            RETURNING id
            """,
            (claim_token, turn_id),
        )
        if cursor.fetchone() is None:
            return _saved_turn_result(cursor, turn_id, request_id)

    context, open_issues, issue_thread_id = _load_issue_context(
        connection,
        employee_id,
        conversation_id,
        bound_issue_id,
    )
    connection.commit()

    import asyncio

    from it_support.actions import (
        get_pending_action_for_turn,
        pause_pending_action,
        resolve_action_outcome,
    )
    from it_support.tickets import (
        create_handoff,
        ensure_ticket,
        get_existing_ticket,
        is_handoff_request,
        sync_ticket_for_turn,
    )
    from it_support.workflow.graph import answer_question_async, get_routing_workflow

    routing = cast(
        dict[str, Any],
        get_routing_workflow().invoke(
            {
                "question": sanitize_text(text),
                "issue_context": context,
                "open_issues": open_issues,
            }
        ),
    )
    classification = routing.get("classification")
    handoff_requested = (
        bool(getattr(classification, "handoff_requested", False))
        or routing.get("route") == "ESCALATE"
    )
    if (
        classification is None
        and not handoff_requested
        and is_handoff_request(sanitize_text(text))
    ):
        handoff_requested = True
        routing.update({"route": "ESCALATE", "case_intent": "handoff"})
    if bound_issue_id is not None:
        routing["issue_id"] = str(bound_issue_id)
    routing, invalid_issue_selection = _normalize_routing_issue(routing)
    if invalid_issue_selection:
        handoff_requested = False

    handoff_clarification = False
    status_clarification = False
    status_requested = (
        routing.get("case_intent") == "status"
        or getattr(routing.get("classification"), "case_intent", None) == "status"
    )
    if status_requested and bound_issue_id is None and not routing.get("issue_id"):
        selected_status_issue, status_is_ambiguous = _select_status_issue(open_issues)
        if selected_status_issue is not None:
            routing["issue_id"] = selected_status_issue
        elif status_is_ambiguous:
            routing = {
                "route": "CLARIFY",
                "case_intent": "none",
                "missing_facts": ["which existing issue needs ticket status"],
            }
            status_clarification = True
    if handoff_requested and bound_issue_id is None and not routing.get("issue_id"):
        active_issues = [
            issue
            for issue in open_issues
            if issue["status"] not in {"resolved", "cancelled"}
        ]
        if len(active_issues) == 1:
            routing["issue_id"] = active_issues[0]["id"]
        elif len(active_issues) > 1:
            routing = {
                "route": "CLARIFY",
                "case_intent": "none",
                "missing_facts": ["which existing issue needs human IT help"],
            }
            handoff_requested = False
            handoff_clarification = True
    if (
        bound_issue_id is None
        and not routing.get("issue_id")
        and not status_requested
        and not handoff_requested
        and _is_issue_follow_up(sanitize_text(text))
    ):
        active_issues = [
            issue
            for issue in open_issues
            if issue["status"] not in {"resolved", "cancelled"}
        ]
        if len(active_issues) == 1:
            routing["issue_id"] = active_issues[0]["id"]

    ticket: dict[str, Any] | None = None
    pending_action: dict[str, Any] | None = None
    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        selected_issue, issue_thread_id = _persist_issue_context(
            cursor,
            conversation_id,
            sanitize_text(text),
            routing,
            issue_thread_id or str(turn_id),
        )
        cursor.execute(
            """
            UPDATE public.conversation_turns
            SET issue_id = %s, route = %s
            WHERE id = %s AND status = 'running' AND claim_token = %s
            """,
            (selected_issue, routing.get("route"), turn_id, claim_token),
        )
        if cursor.rowcount != 1:
            raise TurnClaimLost
        case_intent = routing.get("case_intent") or getattr(
            routing.get("classification"), "case_intent", "none"
        )
        status_query = case_intent == "status"
        classification = routing.get("classification")
        failed_attempt = bool(getattr(classification, "attempt", None)) or bool(
            getattr(classification, "recurrence", False)
        )
        case_requires_ticket = (
            routing.get("route") in {"ACTION", "ESCALATE"}
            or (
                routing.get("route") not in {"KNOWLEDGE", "CLARIFY"}
                and case_intent in {"incident", "service_request", "handoff"}
            )
            or (
                routing.get("route") == "KNOWLEDGE"
                and case_intent == "incident"
                and failed_attempt
            )
        )
        if selected_issue is not None:
            cursor.execute(
                """
                UPDATE public.conversation_turns
                SET status = 'failed',
                    error_code = 'stale_claim_recovered',
                    response_snapshot = %s::jsonb,
                    finished_at = clock_timestamp(),
                    updated_at = clock_timestamp()
                WHERE conversation_id = %s
                  AND issue_id = %s
                  AND id <> %s
                  AND status = 'running'
                  AND lease_until < clock_timestamp()
                """,
                (
                    json.dumps(
                        {"answer": "The previous attempt ended before it completed."}
                    ),
                    conversation_id,
                    selected_issue,
                    turn_id,
                ),
            )
            if status_query or not case_requires_ticket:
                ticket = get_existing_ticket(cursor, selected_issue)
            elif handoff_requested:
                ticket = create_handoff(
                    cursor,
                    conversation_id,
                    request_id,
                    sanitize_text(str(routing.get("issue_summary") or text)),
                    selected_issue,
                )
            else:
                ticket = ensure_ticket(
                    cursor,
                    selected_issue,
                    request_id,
                    sanitize_text(str(routing.get("issue_summary") or text)),
                )
            if ticket is not None and not handoff_requested:
                ticket = sync_ticket_for_turn(
                    cursor,
                    ticket,
                    request_id,
                    route=routing.get("route"),
                    resolution_confirmed=bool(
                        getattr(classification, "resolution_confirmed", False)
                    ),
                    recurrence=bool(getattr(classification, "recurrence", False)),
                )
    connection.commit()

    if selected_issue is None and bound_issue_id is not None:
        selected_issue = bound_issue_id

    if selected_issue is not None:
        context, open_issues, issue_thread_id = _load_issue_context(
            connection,
            employee_id,
            conversation_id,
            selected_issue,
        )
        connection.commit()

    result: dict[str, Any]
    _source_cache_ctx = reuse_source_verification()
    _source_cache_ctx.__enter__()
    try:
        if invalid_issue_selection:
            result = {
                "status": "limited",
                "route": "CLARIFY",
                "reason_code": "invalid_issue_selection",
                "answer": "Which existing issue should I continue?",
                "citations": [],
            }
        elif status_clarification:
            result = {
                "status": "limited",
                "route": "CLARIFY",
                "reason_code": "ambiguous_status_issue",
                "answer": "Which existing issue should I check the ticket status for?",
                "citations": [],
            }
        elif handoff_requested and ticket is not None:
            result = {
                "status": "limited",
                "route": "ESCALATE",
                "reason_code": "handoff_saved",
                "answer": (
                    "Your request for human IT assistance was saved. "
                    "An IT support employee can review the ticket summary."
                ),
                "citations": [],
            }
        elif handoff_clarification:
            result = {
                "status": "limited",
                "route": "CLARIFY",
                "reason_code": "ambiguous_handoff_issue",
                "answer": "Which existing issue should human IT support review?",
                "citations": [],
            }
        elif case_intent == "status":
            result = {
                "status": "limited",
                "route": "DIRECT",
                "reason_code": "ticket_status",
                "answer": (
                    f"Ticket {ticket['reference']} is {ticket['status']}."
                    if ticket is not None
                    else "I could not find an owned ticket for that issue."
                ),
                "citations": [],
            }
        else:
            from it_support.workflow.state import ToolContext

            tool_context: ToolContext = {}
            if (
                selected_issue is not None
                and ticket is not None
                and routing.get("route") == "ACTION"
            ):
                from it_support.config.settings import get_config
                from it_support.diagnostics import start_investigation

                phase9_config = get_config().get("phase9", {})
                limits = {
                    "max_calls": int(phase9_config["max_diagnostic_calls"]),
                    "max_retries": int(phase9_config["max_retries"]),
                    "max_failures": int(phase9_config["max_failures"]),
                    "max_elapsed_seconds": int(phase9_config["max_elapsed_seconds"]),
                }
                with (
                    connection.transaction(),
                    connection.cursor(row_factory=dict_row) as cursor,
                ):
                    investigation = start_investigation(
                        cursor, ticket_id=ticket["id"], limits=limits
                    )
                connection.commit()
                tool_context = {
                    "connection": connection,
                    "employee_id": employee_id,
                    "issue_id": selected_issue,
                    "ticket_id": ticket["id"],
                    "turn_id": turn_id,
                    "request_id": request_id,
                    "limits": limits,
                    "investigation_id": investigation["id"],
                    "requested_operation": getattr(
                        classification, "requested_operation", "none"
                    ),
                    "target_scope": getattr(classification, "target_scope", "unknown"),
                }
                ticket_reference = ticket.get("reference")
                if isinstance(ticket_reference, str) and ticket_reference.strip():
                    target_ref = f"ticket:{ticket_reference.strip()}"
                    mcp_target_ref = (
                        get_config().get("mcp", {}).get("target_ref", target_ref)
                    )
                    if (
                        not isinstance(mcp_target_ref, str)
                        or not mcp_target_ref.strip()
                    ):
                        mcp_target_ref = target_ref
                    tool_context.update(
                        {
                            "diagnostic_target_ref": target_ref,
                            "mcp_target_ref": mcp_target_ref,
                            "mcp_expected_outcome": (
                                "Complete the approved support operation for ticket "
                                f"{ticket_reference.strip()}."
                            ),
                            "diagnostic_reader": lambda: {
                                "ticket_reference": ticket_reference.strip(),
                                "ticket_status": ticket["status"],
                                "ticket_version": ticket["version"],
                            },
                        }
                    )
            result = cast(
                dict[str, Any],
                asyncio.run(
                    answer_question_async(
                        sanitize_text(text),
                        thread_id=issue_thread_id or str(turn_id),
                        employee_id=employee_id,
                        issue_context=context,
                        open_issues=open_issues,
                        route=routing.get("route"),
                        classification=routing.get("classification"),
                        missing_facts=list(routing.get("missing_facts") or []),
                        issue_id=str(selected_issue) if selected_issue else None,
                        tool_context=tool_context,
                    ),
                    loop_factory=asyncio.SelectorEventLoop,
                ),
            )
            action_result = cast(dict[str, str], result.get("action_result", {}))
            if tool_context and selected_issue is not None and ticket is not None:
                # Recover the saved proposal even if the agent's tool output was lost.
                with (
                    connection.transaction(),
                    connection.cursor(row_factory=dict_row) as cursor,
                ):
                    pending_action = get_pending_action_for_turn(
                        cursor,
                        turn_id=turn_id,
                        employee_id=employee_id,
                        issue_id=selected_issue,
                        ticket_id=ticket["id"],
                    )
                    ticket = get_existing_ticket(cursor, selected_issue)
                connection.commit()
            if pending_action is not None:
                asyncio.run(
                    pause_pending_action(pending_action, employee_id=employee_id),
                    loop_factory=asyncio.SelectorEventLoop,
                )
                result = {
                    "status": "limited",
                    "route": "ACTION",
                    "reason_code": "pending_approval",
                    "answer": "Your requested change is waiting for independent IT approval. No change has been made.",
                    "citations": [],
                }
            elif action_result:
                result, ticket = resolve_action_outcome(
                    connection,
                    action_result=action_result,
                    ticket=ticket,
                    request_id=request_id,
                )
    except Exception:  # noqa: BLE001
        result = {
            "status": "error",
            "reason_code": "workflow_failed",
            "answer": "I could not verify the company guidance right now. Please try again or contact IT.",
            "citations": [],
        }
    result.setdefault("route", routing.get("route"))

    if issue_id is not None and result.get("issue_id") is None:
        result["issue_id"] = str(issue_id)

    answer = str(result.get("answer", "")).strip() or (
        "I could not verify the company guidance right now. Please try again or contact IT."
    )
    if result.get("status") == "error":
        final_status = "failed"
    elif result.get("route") == "CLARIFY":
        final_status = "needs_input"
    elif result.get("route") == "ESCALATE":
        final_status = "escalated"
    elif result.get("reason_code") == "pending_approval" and pending_action is not None:
        final_status = "pending_approval"
    else:
        final_status = "answered"
    try:
        citations, citations_verified = _verify_citations(result.get("citations", []))
    finally:
        _source_cache_ctx.__exit__(None, None, None)
    if not citations_verified:
        answer = (
            "I could not verify the cited company guidance right now. "
            "Please try again or contact IT."
        )
        final_status = "failed"
        result["reason_code"] = "source_unavailable"
    handoff_status = "saved" if handoff_requested and ticket else None
    next_step = (
        "An IT support employee can review the saved handoff summary."
        if handoff_requested and ticket
        else None
    )

    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            UPDATE public.conversation_turns
            SET issue_id = %s, route = %s
            WHERE id = %s AND status = 'running' AND claim_token = %s
            """,
            (selected_issue, result.get("route"), turn_id, claim_token),
        )
        if cursor.rowcount != 1:
            raise TurnClaimLost
        cursor.execute(
            """
            INSERT INTO public.messages (turn_id, speaker, body, ordinal)
            SELECT %s, 'assistant', %s, COALESCE(MAX(ordinal), 0) + 1
            FROM public.messages WHERE turn_id = %s
            RETURNING id
            """,
            (turn_id, answer, turn_id),
        )
        assistant = cursor.fetchone()
        if assistant is None:
            raise RuntimeError("Assistant message was not created")

        saved_citations: list[dict[str, Any]] = []
        for ordinal, citation in enumerate(citations, start=1):
            if not isinstance(citation, dict):
                continue
            if citation.get("source_kind") == "web":
                cursor.execute(
                    """
                    INSERT INTO public.citations (
                        message_id, ordinal, source_kind, title, chunk_id,
                        source_url, anchor, page_number, content_hash
                    ) VALUES (%s, %s, 'web', %s, NULL, %s, %s, NULL, NULL)
                    RETURNING id, ordinal, source_kind, title, chunk_id,
                              source_url, anchor, page_number, content_hash
                    """,
                    (
                        assistant["id"],
                        ordinal,
                        str(citation.get("file_name", "")),
                        str(citation.get("source_url", "")),
                        citation.get("anchor"),
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO public.citations (
                        message_id, ordinal, source_kind, title, chunk_id,
                        anchor, page_number, content_hash
                    ) VALUES (%s, %s, 'kb', %s, %s, %s, %s, %s)
                    RETURNING id, ordinal, source_kind, title, chunk_id,
                              source_url, anchor, page_number, content_hash
                    """,
                    (
                        assistant["id"],
                        ordinal,
                        str(citation.get("file_name", "")),
                        str(citation.get("chunk_id", "")),
                        str(citation.get("anchor", "")),
                        citation.get("page_number"),
                        citation["content_hash"],
                    ),
                )
            citation_row = cursor.fetchone()
            if citation_row is not None:
                saved_citations.append(citation_row)

        cursor.execute(
            """
            UPDATE public.conversation_turns
            SET status = %s, evidence_status = %s,
                response_snapshot = %s::jsonb, error_code = %s,
                claim_token = NULL, lease_until = NULL,
                finished_at = clock_timestamp()
            WHERE id = %s
              AND status = 'running'
              AND claim_token = %s
              AND lease_until > clock_timestamp()
            """,
            (
                final_status,
                (
                    "web"
                    if any(
                        citation.get("source_kind") == "web"
                        for citation in saved_citations
                    )
                    else "kb"
                )
                if saved_citations
                else (
                    "not_applicable"
                    if result.get("route") != "KNOWLEDGE"
                    else "insufficient"
                ),
                json.dumps(
                    {
                        "answer": answer,
                        "reason_code": result.get("reason_code"),
                        "handoff_status": handoff_status,
                        "next_step": next_step,
                    }
                ),
                result.get("reason_code") if final_status == "failed" else None,
                turn_id,
                claim_token,
            ),
        )
        if cursor.rowcount != 1:
            raise TurnClaimLost
        cursor.execute(
            """
            UPDATE private.request_receipts SET state = 'committed'
            WHERE employee_id = %s AND operation = 'conversation.turn'
              AND request_id = %s
            """,
            (employee_id, request_id),
        )

    return {
        "turn_id": turn_id,
        "request_id": request_id,
        "status": final_status,
        "answer": answer,
        "citations": saved_citations,
        "issue_id": selected_issue,
        "ticket_id": ticket["id"] if ticket else None,
        "ticket_reference": ticket["reference"] if ticket else None,
        "ticket_status": ticket["status"] if ticket else None,
        "handoff_status": handoff_status,
        "next_step": next_step,
    }
