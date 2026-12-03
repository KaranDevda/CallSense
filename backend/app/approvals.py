"""Approval records. A write tool may only run with an approved approval_id (checked in the tool server)."""

from app.db import connect


def record_approval(
    tool: str, status: str = "approved", decided_by: str = "reviewer", run_id: str | None = None
) -> int:
    with connect() as conn:
        row = conn.execute(
            "INSERT INTO approvals (run_id, tool, status, decided_by, decided_at) "
            "VALUES (%s, %s, %s, %s, now()) RETURNING approval_id",
            (run_id, tool, status, decided_by),
        ).fetchone()
    return row[0]
