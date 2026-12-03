from mcp_server.core import ToolError, run_read


def get_customer(customer_id: str | None = None, phone_masked: str | None = None) -> dict:
    """Look up a customer by customer_id OR masked phone (e.g. XXXXXX1234). Returns profile and open tickets."""

    def fn(conn):
        if not customer_id and not phone_masked:
            raise ToolError("invalid_argument", "Give customer_id or phone_masked.")
        row = conn.execute(
            "SELECT customer_id, name, phone_masked FROM customers WHERE customer_id=%s OR phone_masked=%s LIMIT 1",
            (customer_id, phone_masked),
        ).fetchone()
        if not row:
            raise ToolError("not_found", "No such customer.", "Check the id or masked phone.")
        tickets = conn.execute(
            "SELECT ticket_id, order_id, status, subject FROM tickets "
            "WHERE customer_id=%s AND status IN ('open','in_progress') ORDER BY ticket_id",
            (row[0],),
        ).fetchall()
        return {
            "customer_id": row[0],
            "name": row[1],
            "phone_masked": row[2],
            "open_tickets": [
                dict(zip(("ticket_id", "order_id", "status", "subject"), t, strict=True))
                for t in tickets
            ],
        }

    return run_read("get_customer", {"customer_id": customer_id, "phone_masked": phone_masked}, fn)


def search_past_calls(customer_id: str, limit: int = 5) -> dict:
    """Recent call summaries for a customer, newest first (limit 1-20)."""

    def fn(conn):
        if not 1 <= limit <= 20:
            raise ToolError("invalid_argument", "limit must be between 1 and 20.")
        rows = conn.execute(
            "SELECT call_id, summary, created_at FROM calls WHERE customer_id=%s ORDER BY created_at DESC LIMIT %s",
            (customer_id, limit),
        ).fetchall()
        return {
            "calls": [
                {"call_id": r[0], "summary": r[1], "created_at": r[2].isoformat()} for r in rows
            ]
        }

    return run_read("search_past_calls", {"customer_id": customer_id, "limit": limit}, fn)


def get_open_tasks(customer_id: str) -> dict:
    """Open tasks for a customer. Use this to avoid creating a duplicate task."""

    def fn(conn):
        rows = conn.execute(
            "SELECT task_id, title, due_at, priority FROM tasks WHERE customer_id=%s AND status='open' ORDER BY task_id",
            (customer_id,),
        ).fetchall()
        return {
            "tasks": [
                {
                    "task_id": r[0],
                    "title": r[1],
                    "due_at": r[2].isoformat() if r[2] else None,
                    "priority": r[3],
                }
                for r in rows
            ]
        }

    return run_read("get_open_tasks", {"customer_id": customer_id}, fn)
