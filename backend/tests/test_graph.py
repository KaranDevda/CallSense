import uuid

import pytest

from app.graph import runner
from app.graph.deps import deps
from app.graph.guardrails import MAX_ACTIONS, check_actions
from app.schemas.actions import ProposedAction
from app.schemas.transcript import Transcript
from tests.fakes import RoutedClient

TURNS = [
    {"speaker": "agent", "text": "Namaste, ShopKart support.", "start": 0},
    {
        "speaker": "customer",
        "text": "Mera order 45821 ka refund nahi aaya, 1,299 rupaye.",
        "start": 5,
    },
    {"speaker": "agent", "text": "Sir, aapka OTP bata dijiye.", "start": 11},
    {"speaker": "customer", "text": "4 4 1 9", "start": 15},
    {
        "speaker": "agent",
        "text": "Refund jaldi aa jayega, main kal shaam 6 baje call karungi.",
        "start": 20,
    },
    {"speaker": "customer", "text": "Theek hai.", "start": 26},
]
TR = Transcript.model_validate({"call_id": "call_1", "language": "hinglish", "turns": TURNS})

TRIAGE = {
    "call_type": "refund_status",
    "language": "hinglish",
    "needs_compliance": True,
    "needs_actions": True,
}
EXTRACT = {
    "intent": "refund_status",
    "secondary_intent": None,
    "entities": {"order_id": "45821", "amount": 1299, "callback_time": "kal shaam 6 baje"},
    "customer_promises": [],
    "agent_promises": [],
}
COMPLIANCE = {
    "flags": [
        {
            "rule_id": "R1",
            "severity": "critical",
            "turn_index": 2,
            "evidence_quote": "aapka OTP bata dijiye",
            "confidence": 0.9,
        }
    ]
}
SUMMARY = {
    "summary": "Customer asked about a pending refund. Agent asked for an OTP and promised a callback.",
    "sentiment_start": "frustrated",
    "sentiment_end": "neutral",
    "resolution_status": "pending",
}


def action(tool, args, quote, turn, reason="because"):
    return {
        "tool": tool,
        "args": args,
        "reason": reason,
        "evidence_quote": quote,
        "turn_index": turn,
    }


FLAG = action(
    "flag_call_for_review",
    {"call_id": "call_1", "rule_id": "R1", "severity": "critical"},
    "aapka OTP bata dijiye",
    2,
)
CALLBACK = action(
    "schedule_callback",
    {"customer_id": "C1", "when": "2099-01-01T18:00:00", "reason": "refund callback"},
    "main kal shaam 6 baje call karungi",
    4,
)
TASK = action(
    "create_task",
    {
        "customer_id": "C1",
        "title": "Check payment gateway logs",
        "due_at": "2099-01-02T10:00:00",
        "priority": "high",
    },
    "Theek hai.",
    5,
)
DUP_TICKET = action(
    "create_task",
    {
        "customer_id": "C1",
        "title": "Callback re refund order 45821",
        "due_at": "2099-01-02T10:00:00",
        "priority": "normal",
    },
    "ka refund nahi aaya",
    1,
)
FAKE_EVIDENCE = action(
    "create_task",
    {
        "customer_id": "C1",
        "title": "Something invented here",
        "due_at": "2099-01-02T10:00:00",
        "priority": "low",
    },
    "I will send a gift",
    4,
)
BAD_TOOL = action("delete_customer", {"customer_id": "C1"}, "Theek hai.", 5)


def planner(*actions):
    return {"actions": list(actions)}


def set_client(**over):
    replies = {
        "triage": TRIAGE,
        "extractor": EXTRACT,
        "compliance": COMPLIANCE,
        "summary": SUMMARY,
        "planner": planner(FLAG, CALLBACK, TASK, DUP_TICKET, FAKE_EVIDENCE, BAD_TOOL),
    }
    replies.update(over)
    deps.client = RoutedClient(**replies)
    return deps.client


@pytest.fixture
def env(db, tmp_path):
    with db() as conn:
        from psycopg.types.json import Jsonb

        conn.execute(
            "UPDATE calls SET transcript=%s WHERE call_id='call_1'",
            (Jsonb(TR.model_dump(mode="json")),),
        )
    old = (deps.client, deps.cache_dir, deps.dry_run)
    deps.cache_dir, deps.dry_run = tmp_path, False

    set_client()
    yield db
    deps.client, deps.cache_dir, deps.dry_run = old


def count(db, table):
    with db() as conn:
        return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


# ---- guardrails (pure code) ----
def check(actions, tasks=(), tickets=()):
    return check_actions(
        [ProposedAction(**a) for a in actions],
        TR,
        call_id="call_1",
        customer_id="C1",
        open_tasks=list(tasks),
        open_tickets=list(tickets),
    )


def test_guardrails_reject_with_reasons():
    ok, bad = check(
        [FLAG, CALLBACK, DUP_TICKET, FAKE_EVIDENCE, BAD_TOOL],
        tickets=[{"ticket_id": "T-1", "order_id": "45821"}],
    )
    assert [a.tool for a in ok] == ["flag_call_for_review", "schedule_callback"]
    assert {r.code for r in bad} == {
        "duplicate_open_ticket",
        "evidence_not_found",
        "tool_not_allowed",
    }


def test_guardrail_duplicate_open_task_and_invalid_args_and_customer():
    dup = action(
        "create_task",
        {
            "customer_id": "C1",
            "title": "check PAYMENT gateway logs",
            "due_at": "2099-01-02T10:00:00",
            "priority": "high",
        },
        "Theek hai.",
        5,
    )
    bad_args = action("create_task", {"customer_id": "C1", "title": "x"}, "Theek hai.", 5)
    other = action(
        "create_task",
        {
            "customer_id": "C2",
            "title": "For somebody else",
            "due_at": "2099-01-02T10:00:00",
            "priority": "low",
        },
        "Theek hai.",
        5,
    )
    no_ev = action(
        "create_task",
        {
            "customer_id": "C1",
            "title": "No evidence here",
            "due_at": "2099-01-02T10:00:00",
            "priority": "low",
        },
        " ",
        5,
    )
    ok, bad = check([dup, bad_args, other, no_ev], tasks=[{"title": "Check payment gateway logs"}])
    assert ok == []
    assert [r.code for r in bad] == [
        "duplicate_open_task",
        "invalid_args",
        "customer_mismatch",
        "evidence_missing",
    ]


def test_guardrail_batch_duplicate_and_limit():
    tasks = [
        action(
            "create_task",
            {
                "customer_id": "C1",
                "title": f"Distinct task number {i}",
                "due_at": "2099-01-02T10:00:00",
                "priority": "low",
            },
            "Theek hai.",
            5,
        )
        for i in range(MAX_ACTIONS + 1)
    ]
    ok, bad = check([*tasks, tasks[0]])
    assert len(ok) == MAX_ACTIONS
    assert {r.code for r in bad} == {"over_limit", "duplicate_in_batch"}


# ---- full pipeline ----
def test_full_run_pauses_then_executes_only_approved(env):
    run_id, status = runner.start_run("call_1")
    assert status == "awaiting_approval"
    pending = runner.pending_actions(run_id)
    assert [a["tool"] for a in pending] == [
        "flag_call_for_review",
        "schedule_callback",
        "create_task",
    ]
    st = runner.get_run(run_id)["result"]
    assert {r["code"] for r in st["rejected_by_guardrails"]} == {
        "duplicate_open_ticket",
        "evidence_not_found",
        "tool_not_allowed",
    }
    assert count(env, "tasks") == count(env, "callbacks") == count(env, "review_flags") == 0

    status = runner.resume_run(
        run_id,
        [
            {"index": 0, "decision": "approve", "decided_by": "asha"},
            {
                "index": 1,
                "decision": "edit",
                "args": {**CALLBACK["args"], "when": "2099-02-02T09:00:00"},
            },
            {"index": 2, "decision": "reject", "note": "not needed"},
        ],
    )
    assert status == "completed"
    assert count(env, "review_flags") == 1 and count(env, "callbacks") == 1
    assert count(env, "tasks") == 0
    with env() as conn:
        when = conn.execute("SELECT scheduled_for FROM callbacks").fetchone()[0]
        assert when.year == 2099 and when.month == 2  # the edit was used
        rows = conn.execute(
            "SELECT a.tool, a.status, a.decided_by FROM approvals a "
            "WHERE run_id=%s ORDER BY approval_id",
            (run_id,),
        ).fetchall()
        assert rows == [
            ("flag_call_for_review", "approved", "asha"),
            ("schedule_callback", "approved", "reviewer"),
            ("create_task", "rejected", "reviewer"),
        ]
        assert conn.execute("SELECT summary FROM calls WHERE call_id='call_1'").fetchone()[0]
    done = runner.get_run(run_id)["result"]
    assert [e["tool"] for e in done["executed"]] == ["flag_call_for_review", "schedule_callback"]


def test_paused_run_survives_restart(env):
    run_id, _ = runner.start_run("call_1")
    # "restart": nothing from the first graph/checkpointer object is reused; a fresh one reads Postgres
    with runner.graph_app() as fresh:
        snap = fresh.get_state({"configurable": {"thread_id": run_id}})
        assert snap.next == ("await_approval",)
    deps.client = RoutedClient()  # a resumed run must not need any model call
    assert runner.resume_run(run_id, [{"index": 0, "decision": "approve"}]) == "completed"
    assert count(env, "review_flags") == 1


def test_no_decision_means_not_executed(env):
    run_id, _ = runner.start_run("call_1")
    runner.resume_run(run_id, [])
    assert count(env, "review_flags") == count(env, "callbacks") == 0
    assert runner.get_run(run_id)["result"]["executed"] == []


def test_invalid_edit_is_never_executed(env):
    run_id, _ = runner.start_run("call_1")
    runner.resume_run(run_id, [{"index": 1, "decision": "edit", "args": {"customer_id": "C9"}}])
    assert count(env, "callbacks") == 0
    appr = runner.get_run(run_id)["result"]["approvals"][1]
    assert appr["decision"] == "reject" and "invalid edit" in appr["note"]


def test_bad_resume_payload_keeps_run_paused(env):
    run_id, _ = runner.start_run("call_1")
    with pytest.raises(ValueError):
        runner.resume_run(run_id, [{"index": 7, "decision": "approve"}])
    assert runner.get_run(run_id)["status"] == "awaiting_approval"
    with pytest.raises(ValueError):
        runner.resume_run(run_id, [{"index": 0, "decision": "edit"}])


def test_every_written_row_has_an_approved_approval(env):
    run_id, _ = runner.start_run("call_1")
    runner.resume_run(run_id, [{"index": i, "decision": "approve"} for i in range(3)])
    with env() as conn:
        for table in ("tasks", "callbacks", "review_flags"):
            bad = conn.execute(
                f"SELECT count(*) FROM {table} t LEFT JOIN approvals a USING (approval_id) "
                "WHERE a.status IS DISTINCT FROM 'approved'"
            ).fetchone()[0]
            assert bad == 0
    assert count(env, "tasks") == 1


def test_resume_twice_is_rejected(env):
    run_id, _ = runner.start_run("call_1")
    runner.resume_run(run_id, [{"index": 0, "decision": "approve"}])
    with pytest.raises(ValueError):
        runner.resume_run(run_id, [{"index": 0, "decision": "approve"}])
    assert count(env, "review_flags") == 1


def test_one_failed_agent_does_not_crash_the_run(env):
    set_client(extractor="this is not json")
    run_id, status = runner.start_run("call_1")
    assert status == "awaiting_approval"
    st = runner.get_run(run_id)["result"]
    assert st["extraction"] is None and st["compliance"] and st["summary"]
    assert any(e.startswith("extractor:") for e in st["errors"])


def test_planner_failure_is_recorded_and_run_completes(env):
    set_client(planner="nope")
    run_id, status = runner.start_run("call_1")
    assert status == "completed"  # nothing to approve
    assert any(e.startswith("planner:") for e in runner.get_run(run_id)["result"]["errors"])


def test_wrong_number_skips_compliance_and_actions(env):
    client = set_client(
        triage={
            **TRIAGE,
            "call_type": "wrong_number",
            "needs_compliance": False,
            "needs_actions": False,
        }
    )
    run_id, status = runner.start_run("call_1")
    assert status == "completed"
    assert "compliance" not in client.seen
    assert runner.get_run(run_id)["result"]["proposed_actions"] == []


def test_trace_rows_record_every_step(env):
    from app.tracing import trace_rows

    run_id, _ = runner.start_run("call_1")
    rows = {r["node"]: r for r in trace_rows(run_id)}
    assert {
        "ingest",
        "triage",
        "extractor",
        "compliance",
        "summary",
        "planner",
        "guardrails",
        "await_approval",
    } <= set(rows)
    assert rows["triage"]["prompt_version"] == "triage-v1" and rows["triage"]["tokens_in"] == 50
    assert rows["triage"]["cost_inr"] > 0 and rows["triage"]["latency_ms"] >= 0
    assert rows["planner"]["detail"]["read_tools"]


def test_dry_run_records_approvals_but_writes_nothing(env):
    deps.dry_run = True
    run_id, _ = runner.start_run("call_1")
    runner.resume_run(run_id, [{"index": i, "decision": "approve"} for i in range(3)])
    assert count(env, "review_flags") == count(env, "tasks") == 0
    ex = runner.get_run(run_id)["result"]["executed"]
    assert len(ex) == 3 and all(e["dry_run"] for e in ex)
    assert count(env, "approvals") == 3


def test_run_ids_are_unique(env):
    assert runner.create_run("call_1") != runner.create_run("call_1", run_id=uuid.uuid4().hex[:12])


# ---- single-prompt baseline ----
def test_single_prompt_returns_same_schema_and_verifies_evidence(tmp_path):
    from app.agents.single_prompt import run_single_prompt
    from app.schemas.analysis import CallAnalysis

    fake_flag = {**COMPLIANCE["flags"][0], "rule_id": "R5", "evidence_quote": "never said this"}
    reply = {
        "extraction": EXTRACT,
        "summary": SUMMARY,
        "compliance": [*COMPLIANCE["flags"], fake_flag],
        "proposed_actions": [FLAG],
    }
    run = run_single_prompt(
        TR,
        call_id="call_1",
        customer_id="C1",
        client=RoutedClient(single=reply),
        cache_dir=tmp_path,
    )
    assert isinstance(run.output, CallAnalysis)
    assert [f.rule_id for f in run.output.compliance] == ["R1"] and len(run.dropped) == 1
    assert run.output.proposed_actions[0].tool == "flag_call_for_review"
