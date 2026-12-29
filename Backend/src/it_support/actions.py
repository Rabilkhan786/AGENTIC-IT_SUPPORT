"""Authorize, record and verify controlled Phase 9 operations."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID, uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from it_support.config.settings import get_config

ActionDecision = Literal["preapproved", "review_required", "blocked"]
REGISTERED_OPERATIONS = frozenset({"mock_unlock"})
MCP_OPERATION_PREFIX = "mcp:"
_MCP_SENSITIVE_KEY_RE = re.compile(
    r"(?i)(?:password|secret|token|api[_-]?key|authorization|bearer|cookie|private[_-]?key)"
)
_MCP_SENSITIVE_VALUE_RE = re.compile(
    r"(?i)\b(?:password|passwd|pwd|token|secret|api[_-]?key|authorization|bearer)"
    r"\s*[:=]\s*\S+"
)


def is_mcp_operation(operation: str) -> bool:
    """Return whether an operation is a server-owned MCP capability."""
    parts = operation.split(":")
    return len(parts) == 3 and parts[0] == "mcp" and all(parts[1:])


def _mcp_arguments_are_safe(arguments: dict[str, Any]) -> bool:
    """Reject credential-bearing fields before MCP persistence or dispatch."""

    def safe_value(value: Any) -> bool:
        if isinstance(value, str):
            return _MCP_SENSITIVE_VALUE_RE.search(value) is None
        if isinstance(value, dict):
            return all(
                not _MCP_SENSITIVE_KEY_RE.search(str(key)) and safe_value(nested)
                for key, nested in value.items()
            )
        if isinstance(value, (list, tuple)):
            return all(safe_value(nested) for nested in value)
        return True

    return safe_value(arguments)


def _mcp_target_matches_arguments(target_ref: str, arguments: dict[str, Any]) -> bool:
    """Require every known target argument to match the approved target."""
    target_kind, separator, target_value = target_ref.partition(":")
    if not separator or not target_value:
        return False
    argument_names = {
        "ticket": ("ticket", "resource"),
        "account": ("account_id", "resource"),
        "repo": ("owner", "repo"),
    }.get(target_kind)
    if argument_names is None:
        return False
    if target_kind == "repo":
        owner, slash, repository = target_value.partition("/")
        if not slash or not owner or not repository:
            return False
        expected_arguments = {"owner": owner, "repo": repository}
    else:
        expected_arguments = {name: target_value for name in argument_names}
    if "target_ref" in arguments:
        expected_arguments["target_ref"] = target_ref
    target_argument_names = {
        "ticket",
        "resource",
        "account_id",
        "owner",
        "repo",
        "target_ref",
        "target_repo",
    }
    if any(
        name in arguments and name not in expected_arguments
        for name in target_argument_names
    ):
        return False
    if target_kind == "repo":
        return all(
            isinstance(arguments.get(name), str) and arguments[name] == expected
            for name, expected in expected_arguments.items()
        )
    present_arguments = [name for name in expected_arguments if name in arguments]
    return bool(present_arguments) and all(
        isinstance(arguments[name], str) and arguments[name] == expected_arguments[name]
        for name in present_arguments
    )


def _action_target_ref(
    *,
    account_id: Any = None,
    connection_ref: str | None = None,
    target_ref: str | None = None,
) -> str:
    """Resolve the canonical target reference for a registered action."""
    if target_ref:
        return target_ref
    return str(account_id or connection_ref or "")


@dataclass(frozen=True)
class PolicyResult:
    """Describe a deterministic policy decision made outside the model."""

    decision: ActionDecision
    reason_code: str


def evaluate_policy(
    *,
    employee_id: str,
    target_employee_id: str,
    operation: str,
    ticket_status: str,
    issue_status: str,
    arguments: dict[str, Any],
    target_ref: str | None = None,
) -> PolicyResult:
    """Allow only registered operations for the owned active case."""
    if employee_id != target_employee_id:
        return PolicyResult("blocked", "foreign_target")
    if operation not in REGISTERED_OPERATIONS and not is_mcp_operation(operation):
        return PolicyResult("blocked", "operation_not_registered")
    if ticket_status not in {
        "open",
        "in_progress",
        "reopened",
        "waiting_for_employee",
        "pending_approval",
    }:
        return PolicyResult("blocked", "ticket_not_active")
    if issue_status in {"cancelled", "resolved"}:
        return PolicyResult("blocked", "issue_not_active")
    if operation == "mock_unlock" and (
        set(arguments) - {"account_id"} or not arguments.get("account_id")
    ):
        return PolicyResult("blocked", "invalid_arguments")
    if is_mcp_operation(operation) and not target_ref:
        return PolicyResult("blocked", "mcp_target_required")
    if is_mcp_operation(operation) and not arguments:
        return PolicyResult("blocked", "mcp_arguments_required")
    if is_mcp_operation(operation) and not _mcp_arguments_are_safe(arguments):
        return PolicyResult("blocked", "mcp_sensitive_argument")
    if is_mcp_operation(operation) and not _mcp_target_matches_arguments(
        target_ref or "", arguments
    ):
        return PolicyResult("blocked", "mcp_target_unverifiable")
    return PolicyResult("review_required", "independent_review_required")


def proposal_digest(
    *,
    employee_id: str,
    target_ref: str,
    operation: str,
    arguments: dict[str, Any],
    expected_outcome: str,
    policy_revision: str,
    schema_digest: str,
    expires_at: datetime,
) -> str:
    """Hash every material proposal field so later edits cannot reuse approval."""
    payload = {
        "employee_id": employee_id,
        "target_ref": target_ref,
        "operation": operation,
        "arguments": arguments,
        "expected_outcome": expected_outcome,
        "policy_revision": policy_revision,
        "schema_digest": schema_digest,
        "expires_at": expires_at.astimezone(UTC).isoformat(),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def create_action_proposal(
    cursor: Any,
    *,
    issue_id: UUID,
    ticket_id: UUID,
    requester_id: UUID,
    origin_turn_id: UUID,
    thread_id: str,
    proposal_key: str,
    operation: str,
    arguments: dict[str, Any],
    expected_outcome: str,
    policy_revision: str,
    schema_digest: str,
    authorization_mode: ActionDecision,
    reviewer_scope: str | None,
    account_id: UUID | None = None,
    connection_ref: str | None = None,
    target_ref: str | None = None,
    expires_at: datetime | None = None,
) -> dict[str, Any]:
    """Persist one immutable proposal and return the saved server-owned row."""
    if authorization_mode == "blocked":
        raise PermissionError("Blocked actions cannot be proposed")
    expiry_minutes = int(get_config()["phase9"]["approval_expiry_minutes"])
    expiry = expires_at or datetime.now(UTC) + timedelta(minutes=expiry_minutes)
    canonical_target = _action_target_ref(
        account_id=account_id,
        connection_ref=connection_ref,
        target_ref=target_ref,
    )
    digest = proposal_digest(
        employee_id=str(requester_id),
        target_ref=canonical_target,
        operation=operation,
        arguments=arguments,
        expected_outcome=expected_outcome,
        policy_revision=policy_revision,
        schema_digest=schema_digest,
        expires_at=expiry,
    )
    cursor.execute(
        """
        INSERT INTO private.action_requests (
            issue_id, ticket_id, requester_id, account_id,
            connection_ref, target_ref, origin_turn_id, thread_id, proposal_key,
            operation, arguments, expected_outcome, policy_revision,
            schema_digest, authorization_mode, reviewer_scope,
            proposal_digest, status, expires_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
        ON CONFLICT (ticket_id, proposal_key) DO NOTHING
        RETURNING *
        """,
        (
            issue_id,
            ticket_id,
            requester_id,
            account_id,
            connection_ref,
            target_ref,
            origin_turn_id,
            thread_id,
            proposal_key,
            operation,
            Jsonb(arguments),
            expected_outcome,
            policy_revision,
            schema_digest,
            authorization_mode,
            reviewer_scope,
            digest,
            "pending_approval"
            if authorization_mode == "review_required"
            else "pending_execution",
            expiry,
        ),
    )
    row = cursor.fetchone()
    if row is None:
        cursor.execute(
            """
            SELECT * FROM private.action_requests
            WHERE ticket_id = %s AND proposal_key = %s
            FOR UPDATE
            """,
            (ticket_id, proposal_key),
        )
        existing = cursor.fetchone()
        if existing is None:
            raise RuntimeError("Action proposal was not saved")
        expected_digest = (
            digest
            if expires_at is not None
            else proposal_digest(
                employee_id=str(requester_id),
                target_ref=canonical_target,
                operation=operation,
                arguments=arguments,
                expected_outcome=expected_outcome,
                policy_revision=policy_revision,
                schema_digest=schema_digest,
                expires_at=existing["expires_at"],
            )
        )
        if existing["proposal_digest"] != expected_digest or (
            expires_at is not None and existing["expires_at"] != expires_at
        ):
            raise ValueError("Proposal key was reused with different action data")
        return dict(existing)
    return dict(row)


def record_review(
    cursor: Any,
    *,
    action_id: UUID,
    reviewer_id: UUID,
    proposal_digest_value: str,
    decision: Literal["approved", "denied", "cancelled", "expired"],
    reason: str | None = None,
) -> dict[str, Any]:
    """Record one independent decision after rechecking the exact proposal."""
    cursor.execute(
        """
        SELECT a.*, e.role AS reviewer_role, e.is_active AS reviewer_active
        FROM private.action_requests a
        JOIN public.employees e ON e.id = %s
        WHERE a.action_id = %s
        FOR UPDATE OF a
        """,
        (reviewer_id, action_id),
    )
    action = cursor.fetchone()
    if action is None:
        # Allow read-only replay lookup when RLS hides non-pending rows from FOR UPDATE.
        cursor.execute(
            """
            SELECT a.*, e.role AS reviewer_role, e.is_active AS reviewer_active
            FROM private.action_requests a
            JOIN public.employees e ON e.id = %s
            WHERE a.action_id = %s
            """,
            (reviewer_id, action_id),
        )
        action = cursor.fetchone()
    if (
        action is None
        or action["reviewer_role"] != "reviewer"
        or not action["reviewer_active"]
    ):
        raise PermissionError("Only an independent reviewer may decide an action")
    if action["requester_id"] == reviewer_id:
        raise PermissionError("The requester cannot approve their own action")
    if action["proposal_digest"] != proposal_digest_value:
        raise ValueError("The proposal changed and needs fresh review")
    now = datetime.now(UTC)
    if action["expires_at"] <= now and decision != "expired":
        raise ValueError("The action has expired")
    if decision == "expired" and action["expires_at"] > now:
        raise ValueError("The action has not expired")
    if action["status"] != "pending_approval":
        cursor.execute(
            """
            SELECT decision, proposal_digest
            FROM private.approvals
            WHERE action_id = %s
            """,
            (action_id,),
        )
        previous = cursor.fetchone()
        if (
            previous is not None
            and previous["proposal_digest"] == proposal_digest_value
            and previous["decision"] == decision
        ):
            replayed = dict(action)
            replayed["_review_replayed"] = True
            return replayed
        raise ValueError("The action is no longer awaiting review")
    next_status = "pending_execution" if decision == "approved" else decision
    cursor.execute(
        """
        INSERT INTO private.approvals (
            action_id, proposal_digest, reviewer_id, decision, reason
        ) VALUES (%s, %s, %s, %s, %s)
        """,
        (action_id, proposal_digest_value, reviewer_id, decision, reason),
    )
    cursor.execute(
        """
        UPDATE private.action_requests
        SET status = %s, updated_at = now()
        WHERE action_id = %s
        RETURNING *
        """,
        (next_status, action_id),
    )
    updated = cursor.fetchone()
    if updated is None:
        raise RuntimeError("Action review was not saved")
    return dict(updated)


def execute_registered_action(
    cursor: Any,
    *,
    action_id: UUID,
    dispatch_key: str,
) -> dict[str, Any]:
    """Claim and execute one registered action through the common lifecycle."""
    cursor.execute(
        """
        SELECT a.*
        FROM private.action_requests a
        WHERE a.action_id = %s
        FOR UPDATE
        """,
        (action_id,),
    )
    action = cursor.fetchone()
    if action is None:
        raise ValueError("Action was not found")
    if action["operation"] not in REGISTERED_OPERATIONS:
        raise ValueError("Action operation is not registered")
    if action["status"] != "pending_execution":
        cursor.execute(
            "SELECT * FROM private.action_executions WHERE action_id = %s",
            (action_id,),
        )
        existing = cursor.fetchone()
        if existing is not None:
            return dict(existing)
        raise ValueError("Action is not approved for execution")
    _revalidate_action(cursor, action)

    cursor.execute(
        """
        INSERT INTO private.execution_claims(action_id, dispatch_key, proposal_digest)
        VALUES (%s, %s, %s)
        ON CONFLICT (action_id) DO NOTHING
        RETURNING action_id
        """,
        (action_id, dispatch_key, action["proposal_digest"]),
    )
    claim = cursor.fetchone()
    if claim is None:
        cursor.execute(
            "SELECT * FROM private.action_executions WHERE action_id = %s",
            (action_id,),
        )
        existing = cursor.fetchone()
        if existing is None:
            raise RuntimeError("Execution claim exists without a receipt")
        return dict(existing)

    cursor.execute(
        "SELECT is_locked FROM public.accounts WHERE id = %s FOR UPDATE",
        (action["account_id"],),
    )
    account = cursor.fetchone()
    if account is None:
        raise ValueError("Account was not found")
    locked_before = bool(account["is_locked"])
    cursor.execute(
        "UPDATE public.accounts SET is_locked = false WHERE id = %s",
        (action["account_id"],),
    )
    cursor.execute(
        """
        INSERT INTO private.action_executions(
            action_id, result, locked_before, locked_after
        ) VALUES (%s, %s, %s, false)
        RETURNING *
        """,
        (action_id, "succeeded" if locked_before else "no_op", locked_before),
    )
    execution = cursor.fetchone()
    if execution is None:
        raise RuntimeError("Execution receipt was not saved")
    cursor.execute(
        """
        UPDATE private.action_requests
        SET status = 'pending_verification', updated_at = now()
        WHERE action_id = %s
        """,
        (action_id,),
    )
    return dict(execution)


def verify_registered_action(cursor: Any, *, execution_id: UUID) -> bool:
    """Verify one saved action receipt and update its ticket exactly once."""
    cursor.execute(
        """
        SELECT e.execution_id, a.action_id, a.operation, a.account_id,
               a.ticket_id
        FROM private.action_executions e
        JOIN private.action_requests a ON a.action_id = e.action_id
        WHERE e.execution_id = %s
        """,
        (execution_id,),
    )
    row = cursor.fetchone()
    if row is None:
        raise ValueError("Execution receipt was not found")
    if row["operation"] != "mock_unlock":
        raise ValueError("Action operation is not registered")
    cursor.execute(
        "SELECT is_locked FROM public.accounts WHERE id = %s",
        (row["account_id"],),
    )
    account = cursor.fetchone()
    verified = account is not None and not account["is_locked"]
    cursor.execute(
        """
        INSERT INTO private.execution_verifications(
            execution_id, check_key, check_name, result, evidence_ref
        ) VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (execution_id, check_key) DO NOTHING
        """,
        (
            execution_id,
            "account-unlocked",
            "mock account state",
            "passed" if verified else "failed",
            str(row["account_id"]),
        ),
    )
    cursor.execute(
        """
        UPDATE private.action_requests
        SET status = %s, updated_at = now()
        WHERE action_id = %s
        """,
        ("verified" if verified else "failed", row["action_id"]),
    )
    from it_support.tickets import transition_ticket

    cursor.execute(
        "SELECT status FROM public.tickets WHERE id = %s",
        (row["ticket_id"],),
    )
    ticket = cursor.fetchone()
    if ticket is not None:
        if ticket["status"] == "pending_approval":
            transition_ticket(
                cursor,
                row["ticket_id"],
                f"execution:{execution_id}",
                "in_progress",
                "execution",
                "Approved action execution started",
            )
            ticket["status"] = "in_progress"
        if verified and ticket["status"] in {"open", "in_progress", "reopened"}:
            transition_ticket(
                cursor,
                row["ticket_id"],
                f"verification:{execution_id}",
                "resolved",
                "verification",
                "Registered action was independently verified",
            )
        elif not verified and ticket["status"] in {"open", "in_progress", "reopened"}:
            transition_ticket(
                cursor,
                row["ticket_id"],
                f"verification:{execution_id}",
                "escalated",
                "verification",
                "Registered action could not be independently verified",
            )
    return verified


def _revalidate_action(cursor: Any, action: Any) -> None:
    """Recheck the saved actor, target, policy, digest and current case state."""
    cursor.execute(
        """
        SELECT t.status AS ticket_status, i.status AS issue_status,
               c.employee_id AS owner_id, requester.is_active AS requester_active,
               ac.employee_id AS account_owner
        FROM public.tickets t
        JOIN public.issues i ON i.id = t.issue_id
        JOIN public.conversations c ON c.id = i.conversation_id
        JOIN public.employees requester ON requester.id = %s
        LEFT JOIN public.accounts ac ON ac.id = %s
        WHERE t.id = %s AND i.id = %s
        FOR UPDATE OF t, i, c
        """,
        (
            action["requester_id"],
            action["account_id"],
            action["ticket_id"],
            action["issue_id"],
        ),
    )
    current = cursor.fetchone()
    if current is None:
        raise PermissionError("Action ownership or issue binding is no longer valid")
    if current["owner_id"] != action["requester_id"]:
        raise PermissionError("Action requester no longer owns the ticket")
    if not current["requester_active"]:
        raise PermissionError("Action requester is inactive")
    if (
        action["operation"] == "mock_unlock"
        and current["account_owner"] != action["requester_id"]
    ):
        raise PermissionError("Action target is not owned by the requester")
    if action["expires_at"] <= datetime.now(UTC):
        raise ValueError("Action has expired")
    canonical_target = _action_target_ref(
        account_id=action["account_id"],
        connection_ref=action["connection_ref"],
        target_ref=action.get("target_ref"),
    )
    expected_digest = proposal_digest(
        employee_id=str(action["requester_id"]),
        target_ref=canonical_target,
        operation=action["operation"],
        arguments=action["arguments"],
        expected_outcome=action["expected_outcome"],
        policy_revision=action["policy_revision"],
        schema_digest=action["schema_digest"],
        expires_at=action["expires_at"],
    )
    if expected_digest != action["proposal_digest"]:
        raise ValueError("Action proposal digest no longer matches")
    policy = evaluate_policy(
        employee_id=str(action["requester_id"]),
        target_employee_id=str(action["requester_id"]),
        operation=action["operation"],
        ticket_status=current["ticket_status"],
        issue_status=current["issue_status"],
        arguments=action["arguments"],
        target_ref=action.get("target_ref"),
    )
    if (
        policy.decision != "review_required"
        or action["authorization_mode"] != policy.decision
    ):
        raise PermissionError("Current policy no longer permits this action")


def review_action(
    connection: Any,
    *,
    action_id: UUID,
    reviewer_id: UUID,
    proposal_digest_value: str,
    decision: Literal["approved", "denied", "cancelled", "expired"],
    reason: str | None = None,
) -> dict[str, Any]:
    """Record an independent decision, resume the action thread and finish safely."""
    from it_support.workflow.graph import resume_action_after_review

    connection.execute(
        "SELECT set_config('app.employee_id', %s, false)", (str(reviewer_id),)
    )
    connection.commit()
    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        action = record_review(
            cursor,
            action_id=action_id,
            reviewer_id=reviewer_id,
            proposal_digest_value=proposal_digest_value,
            decision=decision,
            reason=reason,
        )
    connection.commit()

    if not action.get("_review_replayed", False) and not is_mcp_operation(
        action["operation"]
    ):
        asyncio.run(
            resume_action_after_review(
                str(action_id),
                str(action["requester_id"]),
                decision,
                action["thread_id"],
            ),
            loop_factory=asyncio.SelectorEventLoop,
        )

    if decision != "approved":
        with (
            connection.transaction(),
            connection.cursor(row_factory=dict_row) as cursor,
        ):
            cursor.execute(
                "SELECT set_config('app.employee_id', %s, false)",
                (str(action["requester_id"]),),
            )
            cursor.execute(
                "SELECT status FROM public.tickets WHERE id = %s FOR UPDATE",
                (action["ticket_id"],),
            )
            ticket = cursor.fetchone()
            if ticket is not None and ticket["status"] == "pending_approval":
                from it_support.tickets import transition_ticket

                transition_ticket(
                    cursor,
                    action["ticket_id"],
                    f"review:{action_id}",
                    "in_progress",
                    "approval",
                    f"Action review ended with {decision}",
                )
        return {"action_id": action_id, "status": decision, "executed": False}

    if is_mcp_operation(action["operation"]):
        connection.execute(
            "SELECT set_config('app.employee_id', %s, false)",
            (str(action["requester_id"]),),
        )
        connection.commit()
        try:
            execution = asyncio.run(
                execute_mcp_action(
                    connection,
                    action_id=action_id,
                    dispatch_key=f"dispatch:{action_id}",
                ),
                loop_factory=asyncio.SelectorEventLoop,
            )
            verification_result: Literal["passed", "failed", "unknown"] = "unknown"
            verified = verify_mcp_action(
                connection,
                execution_id=execution["execution_id"],
                result=verification_result,
            )
        finally:
            connection.execute(
                "SELECT set_config('app.employee_id', %s, false)",
                (str(reviewer_id),),
            )
            connection.commit()
        return {
            "action_id": action_id,
            "execution_id": execution["execution_id"],
            "status": "verified"
            if verified is True
            else "failed"
            if verified is False
            else "pending_verification",
            "executed": True,
        }

    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            "SELECT set_config('app.employee_id', %s, false)",
            (str(action["requester_id"]),),
        )
        execution = execute_registered_action(
            cursor,
            action_id=action_id,
            dispatch_key=f"dispatch:{action_id}",
        )
        verified = verify_registered_action(
            cursor,
            execution_id=execution["execution_id"],
        )
        if verified:
            from it_support.diagnostics import finish_investigation

            finish_investigation(cursor, ticket_id=action["ticket_id"])
    connection.commit()
    return {
        "action_id": action_id,
        "execution_id": execution["execution_id"],
        "status": "verified" if verified else "failed",
        "executed": True,
    }


def request_registered_action(
    connection: Any,
    *,
    employee_id: str,
    issue_id: UUID,
    ticket_id: UUID,
    turn_id: UUID,
    request_id: str,
    proposal_ref: str,
    expected_outcome: str,
) -> dict[str, str]:
    """Request one registered operation after ownership and policy checks."""
    if proposal_ref not in REGISTERED_OPERATIONS:
        raise PermissionError("Operation is not registered")
    if not expected_outcome.strip():
        raise ValueError("Expected outcome is required")

    from it_support.tickets import transition_ticket

    with (
        connection.transaction(),
        connection.cursor(row_factory=dict_row) as cursor,
    ):
        cursor.execute(
            """
            SELECT i.status AS issue_status, t.status AS ticket_status,
                   c.employee_id
            FROM public.issues i
            JOIN public.tickets t ON t.issue_id = i.id
            JOIN public.conversations c ON c.id = i.conversation_id
            WHERE i.id = %s AND t.id = %s
            FOR UPDATE OF i, t, c
            """,
            (issue_id, ticket_id),
        )
        owned = cursor.fetchone()
        if owned is None or str(owned["employee_id"]) != employee_id:
            raise PermissionError("The action ticket is not owned by the employee")

        cursor.execute(
            """
            SELECT id, is_locked FROM public.accounts
            WHERE employee_id = %s FOR UPDATE
            """,
            (employee_id,),
        )
        account = cursor.fetchone()
        if account is None:
            return {"status": "limited", "reason_code": "account_unavailable"}
        if not account["is_locked"]:
            return {
                "status": "limited",
                "reason_code": "account_already_unlocked",
            }
        account_id = account["id"]
        arguments: dict[str, Any] = {"account_id": str(account_id)}

        policy = evaluate_policy(
            employee_id=employee_id,
            target_employee_id=employee_id,
            operation=proposal_ref,
            ticket_status=owned["ticket_status"],
            issue_status=owned["issue_status"],
            arguments=arguments,
        )
        if policy.decision == "blocked":
            return {"status": "limited", "reason_code": policy.reason_code}
        action = create_action_proposal(
            cursor,
            issue_id=issue_id,
            ticket_id=ticket_id,
            requester_id=UUID(employee_id),
            origin_turn_id=turn_id,
            thread_id=f"action/{uuid4()}",
            proposal_key=f"{proposal_ref}:{request_id}",
            operation=proposal_ref,
            arguments=arguments,
            expected_outcome=expected_outcome,
            policy_revision="phase9-v1",
            schema_digest=f"{proposal_ref}-v1",
            authorization_mode=policy.decision,
            reviewer_scope="independent_reviewer",
            account_id=account_id,
        )
        transition_ticket(
            cursor,
            ticket_id,
            request_id,
            "pending_approval",
            "approval",
            "Mock account unlock is awaiting independent review",
            action_id=action["action_id"],
        )
    connection.commit()

    return {
        "status": "pending_approval",
        "action_id": str(action["action_id"]),
        "operation": proposal_ref,
        "reason_code": "pending_approval",
    }


def request_mcp_action(
    connection: Any,
    *,
    employee_id: str,
    issue_id: UUID,
    ticket_id: UUID,
    turn_id: UUID,
    request_id: str,
    server_name: str,
    tool_name: str,
    arguments: dict[str, Any],
    target_ref: str,
    expected_outcome: str,
) -> dict[str, str]:
    """Persist a governed MCP mutation proposal without calling the provider."""
    if not server_name.strip() or not tool_name.strip() or not target_ref.strip():
        raise PermissionError("MCP server, tool and target are required")
    if not expected_outcome.strip():
        raise ValueError("Expected outcome is required")

    operation = f"{MCP_OPERATION_PREFIX}{server_name}:{tool_name}"
    from it_support.tickets import transition_ticket

    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT i.status AS issue_status, t.status AS ticket_status,
                   c.employee_id
            FROM public.issues i
            JOIN public.tickets t ON t.issue_id = i.id
            JOIN public.conversations c ON c.id = i.conversation_id
            WHERE i.id = %s AND t.id = %s
            FOR UPDATE OF i, t, c
            """,
            (issue_id, ticket_id),
        )
        owned = cursor.fetchone()
        if owned is None or str(owned["employee_id"]) != employee_id:
            raise PermissionError("The action ticket is not owned by the employee")

        policy = evaluate_policy(
            employee_id=employee_id,
            target_employee_id=employee_id,
            operation=operation,
            ticket_status=owned["ticket_status"],
            issue_status=owned["issue_status"],
            arguments=arguments,
            target_ref=target_ref,
        )
        if policy.decision == "blocked":
            return {"status": "limited", "reason_code": policy.reason_code}

        action = create_action_proposal(
            cursor,
            issue_id=issue_id,
            ticket_id=ticket_id,
            requester_id=UUID(employee_id),
            origin_turn_id=turn_id,
            thread_id=f"action/{uuid4()}",
            proposal_key=f"{operation}:{request_id}",
            operation=operation,
            arguments=arguments,
            expected_outcome=expected_outcome,
            policy_revision="mcp-v1",
            schema_digest=f"{operation}-v1",
            authorization_mode=policy.decision,
            reviewer_scope="independent_reviewer",
            connection_ref=server_name,
            target_ref=target_ref,
        )
        transition_ticket(
            cursor,
            ticket_id,
            request_id,
            "pending_approval",
            "approval",
            "MCP operation is awaiting independent review",
            action_id=action["action_id"],
        )
    connection.commit()
    return {
        "status": "pending_approval",
        "action_id": str(action["action_id"]),
        "operation": operation,
        "reason_code": "pending_approval",
    }


async def execute_mcp_action(
    connection: Any,
    *,
    action_id: UUID,
    dispatch_key: str,
) -> dict[str, Any]:
    """Claim and invoke one approved MCP mutation after committing the claim."""
    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            "SELECT * FROM private.action_requests WHERE action_id = %s FOR UPDATE",
            (action_id,),
        )
        action = cursor.fetchone()
        if action is None or not is_mcp_operation(action["operation"]):
            raise ValueError("MCP action was not found")
        if action["status"] != "pending_execution":
            cursor.execute(
                "SELECT * FROM private.action_executions WHERE action_id = %s",
                (action_id,),
            )
            existing = cursor.fetchone()
            if existing is None:
                raise ValueError("MCP action is not approved for execution")
            return dict(existing)
        _revalidate_action(cursor, action)
        cursor.execute(
            """
            INSERT INTO private.execution_claims(action_id, dispatch_key, proposal_digest)
            VALUES (%s, %s, %s)
            ON CONFLICT (action_id) DO NOTHING
            RETURNING action_id
            """,
            (action_id, dispatch_key, action["proposal_digest"]),
        )
        if cursor.fetchone() is None:
            cursor.execute(
                "SELECT * FROM private.action_executions WHERE action_id = %s",
                (action_id,),
            )
            existing = cursor.fetchone()
            if existing is None:
                raise RuntimeError("MCP execution claim exists without a receipt")
            return dict(existing)
        cursor.execute(
            "UPDATE private.action_requests SET status = 'executing', updated_at = now() WHERE action_id = %s",
            (action_id,),
        )
    connection.commit()

    from it_support.tools import load_approved_mcp_tools

    _, server_name, tool_name = action["operation"].split(":", 2)
    if action.get("connection_ref") != server_name:
        raise PermissionError("MCP action server binding is invalid")
    try:
        tools = await load_approved_mcp_tools(
            governed=False,
            server_name=server_name,
            tool_name=tool_name,
        )
        tool = next(
            (candidate for candidate in tools if candidate.name == tool_name), None
        )
        if tool is None:
            raise PermissionError("Approved MCP tool is unavailable")
        result = await tool.ainvoke(action["arguments"])
        result_code = "succeeded"
        provider_ref = (
            str(result.get("id"))
            if isinstance(result, dict) and isinstance(result.get("id"), str)
            else None
        )
        error_code = None
    except Exception as error:  # noqa: BLE001
        result_code = "failed"
        provider_ref = None
        error_code = f"provider_outcome_uncertain:{type(error).__name__}"

    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            INSERT INTO private.action_executions(
                action_id, result, provider_ref, error_code
            ) VALUES (%s, %s, %s, %s)
            RETURNING *
            """,
            (action_id, result_code, provider_ref, error_code),
        )
        execution = cursor.fetchone()
        if execution is None:
            raise RuntimeError("MCP execution receipt was not saved")
        cursor.execute(
            "UPDATE private.action_requests SET status = 'pending_verification', updated_at = now() WHERE action_id = %s",
            (action_id,),
        )
    connection.commit()
    return dict(execution)


def verify_mcp_action(
    connection: Any,
    *,
    execution_id: UUID,
    result: Literal["passed", "failed", "unknown"],
    evidence_ref: str | None = None,
) -> bool | None:
    """Persist an independent MCP verification without trusting the provider response."""
    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT e.execution_id, a.action_id, a.operation,
                   a.ticket_id, t.status AS ticket_status
            FROM private.action_executions e
            JOIN private.action_requests a ON a.action_id = e.action_id
            JOIN public.tickets t ON t.id = a.ticket_id
            WHERE e.execution_id = %s
            """,
            (execution_id,),
        )
        row = cursor.fetchone()
        if row is None or not is_mcp_operation(row["operation"]):
            raise ValueError("MCP execution receipt was not found")
        cursor.execute(
            """
            INSERT INTO private.execution_verifications(
                execution_id, check_key, check_name, result, evidence_ref
            ) VALUES (%s, 'mcp-independent-check', 'MCP independent verification', %s, %s)
            ON CONFLICT (execution_id, check_key) DO NOTHING
            """,
            (execution_id, result, evidence_ref),
        )
        cursor.execute(
            "UPDATE private.action_requests SET status = %s, updated_at = now() WHERE action_id = %s",
            (
                "verified"
                if result == "passed"
                else "failed"
                if result == "failed"
                else "pending_verification",
                row["action_id"],
            ),
        )
        if result == "passed" and row["ticket_status"] == "pending_approval":
            from it_support.tickets import transition_ticket

            transition_ticket(
                cursor,
                row["ticket_id"],
                f"verification:{execution_id}",
                "in_progress",
                "verification",
                "MCP operation was independently verified",
                action_id=row["action_id"],
            )
        elif result == "failed" and row["ticket_status"] in {
            "pending_approval",
            "in_progress",
            "reopened",
        }:
            from it_support.tickets import transition_ticket

            transition_ticket(
                cursor,
                row["ticket_id"],
                f"verification:{execution_id}",
                "escalated",
                "verification",
                "MCP operation could not be independently verified",
                action_id=row["action_id"],
            )
    connection.commit()
    return {"passed": True, "failed": False, "unknown": None}[result]


def get_pending_action_for_turn(
    cursor: Any,
    *,
    turn_id: UUID,
    employee_id: str,
    issue_id: UUID,
    ticket_id: UUID,
) -> dict[str, Any] | None:
    """Recover the latest pending-approval proposal created by the current turn."""
    cursor.execute(
        """
        SELECT * FROM private.action_requests
        WHERE origin_turn_id = %s AND requester_id = %s
          AND issue_id = %s AND ticket_id = %s
          AND status = 'pending_approval'
        ORDER BY created_at DESC
        LIMIT 1
        """,
        (turn_id, employee_id, issue_id, ticket_id),
    )
    row = cursor.fetchone()
    return dict(row) if row is not None else None


async def pause_pending_action(
    pending_action: dict[str, Any],
    *,
    employee_id: str,
) -> Any:
    """Build safe review state from a saved proposal and pause its action thread."""
    from it_support.workflow.graph import pause_action_for_review
    from it_support.workflow.state import ActionWorkflowState

    action_state: ActionWorkflowState = {
        "action_id": str(pending_action["action_id"]),
        "thread_id": pending_action["thread_id"],
        "ticket_id": str(pending_action["ticket_id"]),
        "employee_id": employee_id,
        "operation": pending_action["operation"],
        "target_ref": _action_target_ref(
            account_id=pending_action["account_id"],
            connection_ref=pending_action["connection_ref"],
            target_ref=pending_action.get("target_ref"),
        ),
        "arguments": {
            "keys": ",".join(sorted(str(key) for key in pending_action["arguments"]))
        },
        "policy_revision": pending_action["policy_revision"],
        "proposal_digest": pending_action["proposal_digest"],
        "expires_at": pending_action["expires_at"].isoformat(),
    }
    return await pause_action_for_review(action_state, employee_id=employee_id)


def resolve_action_outcome(
    connection: Any,
    *,
    action_result: dict[str, str],
    ticket: dict[str, Any] | None,
    request_id: str,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Handle a non-pending action outcome, escalating failed tickets safely."""
    reason = action_result.get("reason_code", "operation_limited")
    failed = action_result.get("status") == "failed"
    if (
        failed
        and ticket is not None
        and ticket["status"]
        in {"open", "in_progress", "reopened", "waiting_for_employee"}
    ):
        from it_support.diagnostics import finish_investigation
        from it_support.tickets import transition_ticket

        with (
            connection.transaction(),
            connection.cursor(row_factory=dict_row) as cursor,
        ):
            ticket = transition_ticket(
                cursor,
                ticket["id"],
                request_id,
                "escalated",
                "handoff",
                "The requested operation could not proceed safely",
            )
            finish_investigation(cursor, ticket_id=ticket["id"])
        connection.commit()
    result: dict[str, Any] = {
        "status": "limited",
        "route": "ESCALATE" if failed else "ACTION",
        "reason_code": reason,
        "answer": (
            "The requested change could not proceed safely. IT assistance is required."
            if failed
            else "No change has been made. Please confirm the intended operation on your own authorized resource."
            if reason == "operation_not_confirmed"
            else "No change has been made. The requested operation was not necessary or could not be performed."
        ),
        "citations": [],
    }
    return result, ticket
