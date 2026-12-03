"""Shared plumbing for MCP tools: structured errors, approval check, idempotency, call logging."""

import json
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

import psycopg
from psycopg.types.json import Jsonb

from app.db import connect

IST = ZoneInfo("Asia/Kolkata")


class ToolError(Exception):
    """A failure the calling agent can act on (not a stack trace)."""

    def __init__(self, code: str, message: str, hint: str = ""):
        super().__init__(message)
        self.code, self.message, self.hint = code, message, hint

    def as_dict(self) -> dict:
        return {
            "ok": False,
            "error": {"code": self.code, "message": self.message, "hint": self.hint},
        }


def aware(dt: datetime) -> datetime:
    """Naive datetimes are treated as India time (IST)."""
    return dt if dt.tzinfo else dt.replace(tzinfo=IST)


def _log(conn, tool, kind, args, approval_id, key, status, result=None, code=None):
    conn.execute(
        "INSERT INTO tool_calls (tool, kind, args, approval_id, idempotency_key, status, result, error_code) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (
            tool,
            kind,
            Jsonb(json.loads(json.dumps(args, default=str))),
            approval_id,
            key,
            status,
            Jsonb(result) if result is not None else None,
            code,
        ),
    )


def run_read(tool: str, args: dict, fn: Callable) -> dict:
    try:
        with connect() as conn:
            result = fn(conn)
            _log(conn, tool, "read", args, None, None, "ok", result)
        return {"ok": True, "result": result}
    except ToolError as e:
        with connect() as conn:
            _log(conn, tool, "read", args, None, None, "error", code=e.code)
        return e.as_dict()


def _check_approval(conn, tool: str, approval_id: int | None) -> None:
    if approval_id is None:
        raise ToolError(
            "approval_required",
            "Write tools need an approval_id.",
            "Ask a human reviewer to approve this action first.",
        )
    row = conn.execute(
        "SELECT tool, status FROM approvals WHERE approval_id=%s", (approval_id,)
    ).fetchone()
    if row is None:
        raise ToolError("approval_not_found", f"approval_id {approval_id} does not exist.")
    if row[1] != "approved":
        raise ToolError(
            "approval_not_approved",
            f"approval {approval_id} has status '{row[1]}', not 'approved'.",
        )
    if row[0] != tool:
        raise ToolError(
            "approval_tool_mismatch",
            f"approval {approval_id} was granted for '{row[0]}', not '{tool}'.",
        )


def run_write(
    tool: str, args: dict, approval_id: int | None, key: str | None, fn: Callable
) -> dict:
    """Approval check -> idempotent replay -> do the write -> log, all in one transaction."""
    try:
        if not key:
            raise ToolError(
                "idempotency_key_required",
                "Write tools need an idempotency_key.",
                "Use a stable key per intended action, e.g. '<run_id>:<action_index>'.",
            )
        with connect() as conn, conn.transaction():
            _check_approval(conn, tool, approval_id)
            prev = conn.execute(
                "SELECT result FROM tool_calls WHERE tool=%s AND idempotency_key=%s AND status='ok'",
                (tool, key),
            ).fetchone()
            if prev:
                return {"ok": True, "result": prev[0], "idempotent_replay": True}
            result = fn(conn)
            _log(conn, tool, "write", args, approval_id, key, "ok", result)
        return {"ok": True, "result": result, "idempotent_replay": False}
    except (
        psycopg.errors.UniqueViolation
    ):  # lost a race with the same key: return the winner's result
        with connect() as conn:
            prev = conn.execute(
                "SELECT result FROM tool_calls WHERE tool=%s AND idempotency_key=%s AND status='ok'",
                (tool, key),
            ).fetchone()
        return {"ok": True, "result": prev[0], "idempotent_replay": True}
    except ToolError as e:
        with connect() as conn:
            _log(conn, tool, "write", args, approval_id, key, "error", code=e.code)
        return e.as_dict()
