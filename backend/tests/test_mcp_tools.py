import asyncio
import json
from datetime import datetime, timedelta

from app.approvals import record_approval
from mcp_server import tools_read as r
from mcp_server import tools_write as w

FUTURE = datetime.now() + timedelta(days=1)


def count(db, table):
    with db() as c:
        return c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def task(approval, key="k1", **kw):
    args = {
        "customer_id": "C1",
        "title": "Callback",
        "due_at": FUTURE,
        "priority": "normal",
        "evidence": "kal shaam 6 baje",
        "approval_id": approval,
        "idempotency_key": key,
    } | kw
    return w.create_task(**args)


# ---- read tools ----
def test_get_customer_by_id_and_phone(db):
    a = r.get_customer(customer_id="C1")
    assert a["ok"] and a["result"]["open_tickets"][0]["ticket_id"] == "T-1"
    assert r.get_customer(phone_masked="XXXXXX1234")["result"]["customer_id"] == "C1"


def test_get_customer_errors_are_structured(db):
    e = r.get_customer(customer_id="nope")
    assert e["ok"] is False and e["error"]["code"] == "not_found"
    assert r.get_customer()["error"]["code"] == "invalid_argument"


def test_search_past_calls_and_limit(db):
    assert r.search_past_calls("C1")["result"]["calls"][0]["summary"] == "Refund query"
    assert r.search_past_calls("C1", limit=0)["error"]["code"] == "invalid_argument"


def test_get_open_tasks(db):
    assert r.get_open_tasks("C1")["result"]["tasks"] == []
    task(record_approval("create_task"))
    assert r.get_open_tasks("C1")["result"]["tasks"][0]["title"] == "Callback"


# ---- approval enforcement ----
def test_write_without_approval_is_rejected(db):
    res = task(None)
    assert res["error"]["code"] == "approval_required" and count(db, "tasks") == 0
    assert task(999)["error"]["code"] == "approval_not_found"


def test_pending_or_rejected_or_wrong_tool_approval_is_rejected(db):
    assert (
        task(record_approval("create_task", "pending"))["error"]["code"] == "approval_not_approved"
    )
    assert (
        task(record_approval("create_task", "rejected"))["error"]["code"] == "approval_not_approved"
    )
    assert task(record_approval("draft_email"))["error"]["code"] == "approval_tool_mismatch"
    assert count(db, "tasks") == 0


def test_every_write_tool_rejects_missing_approval(db):
    calls = [
        w.schedule_callback("C1", FUTURE, "r", "e", None, "k"),
        w.draft_email("C1", "s", "b", "e", None, "k"),
        w.flag_call_for_review("call_1", "R1", "critical", "e", None, "k"),
        w.update_ticket_status("T-1", "resolved", "n", None, "k"),
    ]
    assert all(c["error"]["code"] == "approval_required" for c in calls)
    for t in ("callbacks", "email_drafts", "review_flags"):
        assert count(db, t) == 0


# ---- idempotency ----
def test_same_idempotency_key_creates_one_row(db):
    a = record_approval("create_task")
    first, second = task(a, "same"), task(a, "same")
    assert first["result"] == second["result"] and second["idempotent_replay"] is True
    assert count(db, "tasks") == 1
    task(a, "different")
    assert count(db, "tasks") == 2


def test_missing_idempotency_key_rejected(db):
    assert (
        task(record_approval("create_task"), key="")["error"]["code"] == "idempotency_key_required"
    )


# ---- write tools ----
def test_schedule_callback_must_be_future(db):
    a = record_approval("schedule_callback")
    past = w.schedule_callback("C1", datetime.now() - timedelta(hours=1), "r", "e", a, "k1")
    assert past["error"]["code"] == "invalid_argument" and count(db, "callbacks") == 0
    assert (
        w.schedule_callback("C1", FUTURE, "r", "e", a, "k2")["ok"] and count(db, "callbacks") == 1
    )


def test_draft_email_only_saves_draft(db):
    res = w.draft_email("C1", "Refund update", "Hi", "e", record_approval("draft_email"), "k")
    assert res["result"]["sent"] is False and count(db, "email_drafts") == 1


def test_flag_call_for_review(db):
    a = record_approval("flag_call_for_review")
    assert w.flag_call_for_review("call_1", "R1", "critical", "OTP bata dijiye", a, "k")["ok"]
    assert (
        w.flag_call_for_review("call_zzz", "R1", "critical", "x", a, "k2")["error"]["code"]
        == "not_found"
    )


def test_ticket_transitions(db):
    a = record_approval("update_ticket_status")
    assert (
        w.update_ticket_status("T-1", "closed", "n", a, "k1")["error"]["code"]
        == "invalid_transition"
    )
    assert w.update_ticket_status("T-1", "resolved", "n", a, "k2")["ok"]
    assert w.update_ticket_status("T-1", "closed", "n", a, "k3")["ok"]
    assert (
        w.update_ticket_status("T-1", "open", "n", a, "k4")["error"]["code"] == "invalid_transition"
    )


def test_unknown_customer_error(db):
    assert task(record_approval("create_task"), customer_id="ZZ")["error"]["code"] == "not_found"


# ---- logging ----
def test_every_call_is_logged(db):
    r.get_customer(customer_id="C1")
    r.get_customer(customer_id="nope")
    task(None)
    a = record_approval("create_task")
    task(a)
    with db() as c:
        rows = c.execute(
            "SELECT tool, kind, status, error_code FROM tool_calls ORDER BY id"
        ).fetchall()
    assert rows == [
        ("get_customer", "read", "ok", None),
        ("get_customer", "read", "error", "not_found"),
        ("create_task", "write", "error", "approval_required"),
        ("create_task", "write", "ok", None),
    ]


# ---- through the real MCP protocol ----
def test_tools_listed_and_callable_over_mcp(db):
    from mcp.shared.memory import create_connected_server_and_client_session as connect_mcp

    from mcp_server.server import mcp

    async def go():
        async with connect_mcp(mcp._mcp_server) as client:
            tools = {t.name for t in (await client.list_tools()).tools}
            res = await client.call_tool("get_customer", {"customer_id": "C1"})
            return tools, json.loads(res.content[0].text)

    tools, out = asyncio.run(go())
    assert {"get_customer", "create_task", "update_ticket_status"} <= tools and len(tools) == 8
    assert out["ok"] and out["result"]["name"] == "Test User"
