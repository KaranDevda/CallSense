"""Write tools. Each needs an approved approval_id (verified here, in the server) and an idempotency_key."""

from datetime import UTC, datetime
from typing import Literal

from mcp_server.core import ToolError, aware, run_write

ALLOWED_TRANSITIONS = {
    "open": {"in_progress", "resolved"},
    "in_progress": {"open", "resolved"},
    "resolved": {"open", "closed"},
    "closed": set(),
}
SEVERITY = {"critical", "high", "medium", "low"}


def _need_customer(conn, customer_id: str) -> None:
    if not conn.execute("SELECT 1 FROM customers WHERE customer_id=%s", (customer_id,)).fetchone():
        raise ToolError("not_found", f"customer {customer_id} does not exist.")


def create_task(
    customer_id: str,
    title: str,
    due_at: datetime,
    priority: Literal["low", "normal", "high"],
    evidence: str,
    approval_id: int,
    idempotency_key: str,
) -> dict:
    """Create a follow-up task for a customer. `evidence` = transcript quote justifying it."""

    def fn(conn):
        _need_customer(conn, customer_id)
        if not evidence.strip():
            raise ToolError("invalid_argument", "evidence must not be empty.")
        tid = conn.execute(
            "INSERT INTO tasks (customer_id, title, due_at, priority, evidence, approval_id) "
            "VALUES (%s,%s,%s,%s,%s,%s) RETURNING task_id",
            (customer_id, title, aware(due_at), priority, evidence, approval_id),
        ).fetchone()[0]
        return {"task_id": tid}

    return run_write(
        "create_task",
        locals_args(customer_id, title, due_at, priority, evidence),
        approval_id,
        idempotency_key,
        fn,
    )


def schedule_callback(
    customer_id: str,
    when: datetime,
    reason: str,
    evidence: str,
    approval_id: int,
    idempotency_key: str,
) -> dict:
    """Schedule a callback. `when` must be in the future (naive times are India time)."""

    def fn(conn):
        _need_customer(conn, customer_id)
        if aware(when) <= datetime.now(UTC):
            raise ToolError(
                "invalid_argument", "`when` must be in the future.", "Pick a later time."
            )
        cid = conn.execute(
            "INSERT INTO callbacks (customer_id, scheduled_for, reason, evidence, approval_id) "
            "VALUES (%s,%s,%s,%s,%s) RETURNING callback_id",
            (customer_id, aware(when), reason, evidence, approval_id),
        ).fetchone()[0]
        return {"callback_id": cid}

    return run_write(
        "schedule_callback",
        locals_args(customer_id, when, reason, evidence),
        approval_id,
        idempotency_key,
        fn,
    )


def draft_email(
    customer_id: str, subject: str, body: str, evidence: str, approval_id: int, idempotency_key: str
) -> dict:
    """Save an email DRAFT for a customer. Never sends anything."""

    def fn(conn):
        _need_customer(conn, customer_id)
        did = conn.execute(
            "INSERT INTO email_drafts (customer_id, subject, body, evidence, approval_id) "
            "VALUES (%s,%s,%s,%s,%s) RETURNING draft_id",
            (customer_id, subject, body, evidence, approval_id),
        ).fetchone()[0]
        return {"draft_id": did, "sent": False}

    return run_write(
        "draft_email",
        locals_args(customer_id, subject, body, evidence),
        approval_id,
        idempotency_key,
        fn,
    )


def flag_call_for_review(
    call_id: str,
    rule_id: str,
    severity: Literal["critical", "high", "medium", "low"],
    evidence: str,
    approval_id: int,
    idempotency_key: str,
) -> dict:
    """Send a call to the QA review queue for a compliance rule violation (e.g. rule_id 'R1')."""

    def fn(conn):
        if not conn.execute("SELECT 1 FROM calls WHERE call_id=%s", (call_id,)).fetchone():
            raise ToolError("not_found", f"call {call_id} does not exist.")
        fid = conn.execute(
            "INSERT INTO review_flags (call_id, rule_id, severity, evidence, approval_id) "
            "VALUES (%s,%s,%s,%s,%s) RETURNING flag_id",
            (call_id, rule_id, severity, evidence, approval_id),
        ).fetchone()[0]
        return {"flag_id": fid}

    return run_write(
        "flag_call_for_review",
        locals_args(call_id, rule_id, severity, evidence),
        approval_id,
        idempotency_key,
        fn,
    )


def update_ticket_status(
    ticket_id: str,
    status: Literal["open", "in_progress", "resolved", "closed"],
    note: str,
    approval_id: int,
    idempotency_key: str,
) -> dict:
    """Move a ticket to a new status. Allowed: open->in_progress|resolved, in_progress->open|resolved,
    resolved->open|closed. closed is final."""

    def fn(conn):
        row = conn.execute(
            "SELECT status FROM tickets WHERE ticket_id=%s FOR UPDATE", (ticket_id,)
        ).fetchone()
        if not row:
            raise ToolError("not_found", f"ticket {ticket_id} does not exist.")
        if status not in ALLOWED_TRANSITIONS[row[0]]:
            raise ToolError(
                "invalid_transition",
                f"cannot move ticket from '{row[0]}' to '{status}'.",
                f"allowed from '{row[0]}': {sorted(ALLOWED_TRANSITIONS[row[0]]) or 'none'}",
            )
        conn.execute("UPDATE tickets SET status=%s WHERE ticket_id=%s", (status, ticket_id))
        return {"ticket_id": ticket_id, "from": row[0], "to": status, "note": note}

    return run_write(
        "update_ticket_status",
        locals_args(ticket_id, status, note),
        approval_id,
        idempotency_key,
        fn,
    )


def locals_args(*values) -> dict:
    """Args dict for the tool_calls log (positional, readable)."""
    return {"args": list(values)}
