"""Graph nodes. Each takes (state, meta) via @traced and returns a partial state update."""

from langgraph.types import interrupt

from app import approvals
from app.agents import specialists as sp
from app.agents.planner import read_context, run_planner
from app.db import connect
from app.graph import guardrails
from app.graph.deps import deps
from app.graph.ingest import ingest
from app.schemas.actions import (
    ARG_MODELS,
    ApprovalDecision,
    ExecutedAction,
    ReviewerDecision,
)
from app.schemas.state import CallState
from app.tracing import traced
from mcp_server import tools_write

WRITE_TOOLS = {
    "create_task": tools_write.create_task,
    "schedule_callback": tools_write.schedule_callback,
    "draft_email": tools_write.draft_email,
    "flag_call_for_review": tools_write.flag_call_for_review,
    "update_ticket_status": tools_write.update_ticket_status,
}
assert set(WRITE_TOOLS) == set(ARG_MODELS)  # allowlist and executor can never drift apart


def _kw(agent: str) -> dict:
    return {
        "client": deps.client,
        "cache_dir": deps.cache_dir,
        "prepared": True,
        "model": deps.models.get(agent),
    }


def _specialist(name: str, fn, state: CallState, meta: dict, key: str, **extra) -> dict:
    """Run one specialist; on failure record it and continue (the reviewer will see it)."""
    try:
        run = fn(state.transcript, **_kw(name), **extra)
    except Exception as e:  # noqa: BLE001 - any agent failure is recorded, never crashes the run
        meta["error"] = True
        meta["detail"] = {"error": f"{type(e).__name__}: {e}"}
        return {"errors": [f"{name}: {type(e).__name__}: {str(e)[:200]}"]}
    meta.update(prompt_version=run.prompt_version, model=run.model)
    update: dict = {"dropped": [{"agent": name, **d} for d in run.dropped]}
    if name == "compliance":
        update[key] = run.output.flags
    else:
        update[key] = run.output
    return update


@traced("ingest")
def ingest_node(state: CallState, meta: dict) -> dict:
    tr, cust = ingest(state.call_id, state.customer_id)
    meta["detail"] = {"turns": len(tr.turns), "customer_id": cust}
    return {"transcript": tr, "customer_id": cust}


@traced("triage")
def triage_node(state: CallState, meta: dict) -> dict:
    return _specialist("triage", sp.run_triage, state, meta, "triage")


@traced("extractor")
def extractor_node(state: CallState, meta: dict) -> dict:
    return _specialist("extractor", sp.run_extractor, state, meta, "extraction")


@traced("compliance")
def compliance_node(state: CallState, meta: dict) -> dict:
    return _specialist(
        "compliance",
        sp.run_compliance,
        state,
        meta,
        "compliance",
        verify_evidence=deps.verify_evidence,
        include_examples=deps.include_examples,
    )


@traced("summary")
def summary_node(state: CallState, meta: dict) -> dict:
    return _specialist("summary", sp.run_summary, state, meta, "summary")


@traced("planner")
def planner_node(state: CallState, meta: dict) -> dict:
    if state.triage is not None and not state.triage.needs_actions:
        meta["detail"] = {"skipped": "triage says no actions needed"}
        return {}
    ctx = read_context(state.customer_id)
    try:
        run = run_planner(
            state,
            ctx,
            client=deps.client,
            cache_dir=deps.cache_dir,
            model=deps.models.get("planner"),
        )
    except Exception as e:  # noqa: BLE001 - a failed planner is recorded, run continues
        meta["error"] = True
        meta["detail"] = {"error": f"{type(e).__name__}: {e}", "read_tools": ctx.get("read_tools")}
        return {"errors": [f"planner: {type(e).__name__}: {str(e)[:200]}"]}
    meta.update(prompt_version=run.prompt_version, model=run.model)
    meta["detail"] = {"read_tools": ctx.get("read_tools"), "proposed": len(run.output.actions)}
    return {"proposed_actions": run.output.actions}


@traced("guardrails")
def guardrails_node(state: CallState, meta: dict) -> dict:
    if not state.proposed_actions:
        return {}
    ctx = read_context(state.customer_id)
    open_tickets = (ctx["customer"] or {}).get("open_tickets", [])
    accepted, rejected = guardrails.check_actions(
        state.proposed_actions,
        state.transcript,
        call_id=state.call_id,
        customer_id=state.customer_id,
        open_tasks=ctx["open_tasks"],
        open_tickets=open_tickets,
    )
    meta["detail"] = {"accepted": len(accepted), "rejected": [r.code for r in rejected]}
    return {"proposed_actions": accepted, "rejected_by_guardrails": rejected}


def normalise_decisions(raw: list, n_actions: int) -> list[ReviewerDecision]:
    """Validate what the reviewer sent. Raises ValueError so the API can answer 422 before resuming."""
    decisions = [ReviewerDecision.model_validate(d) for d in raw]
    idx = [d.index for d in decisions]
    if len(set(idx)) != len(idx) or any(i >= n_actions for i in idx):
        raise ValueError("decision indexes must be unique and refer to pending actions")
    for d in decisions:
        if d.decision == "edit" and not d.args:
            raise ValueError(f"decision {d.index}: 'edit' needs args")
    return decisions


@traced("await_approval")
def await_approval_node(state: CallState, meta: dict) -> dict:
    """Pause for a human. On resume this function re-runs from the top, so nothing before
    interrupt() may have side effects. After it: write one approval row per decision FIRST."""
    if not state.proposed_actions:
        meta["detail"] = {"skipped": "no actions to approve"}
        return {}
    payload = {
        "run_id": meta["run_id"],
        "call_id": state.call_id,
        "actions": [a.model_dump(mode="json") for a in state.proposed_actions],
    }
    raw = interrupt(payload)  # <- graph state is checkpointed to Postgres and the run stops here
    decisions = {d.index: d for d in normalise_decisions(raw, len(state.proposed_actions))}
    out: list[ApprovalDecision] = []
    for i, action in enumerate(state.proposed_actions):
        d = decisions.get(i)
        status, final_args, note, by = "rejected", None, "no decision given", "system"
        decision = "reject"
        if d is not None:
            decision, note, by = d.decision, d.note, d.decided_by
            if d.decision == "reject":
                note = d.note or "rejected by reviewer"
            else:
                try:
                    final_args = guardrails.validate_args(action.tool, d.args or action.args)
                    if final_args.get("customer_id", state.customer_id) != state.customer_id:
                        raise ValueError("customer_id cannot be changed")
                    status = "approved"
                except ValueError as e:  # invalid edit: never run it
                    decision, note, final_args = "reject", f"invalid edit: {str(e)[:150]}", None
        approval_id = approvals.record_approval(
            action.tool, status, decided_by=by, run_id=meta["run_id"]
        )
        out.append(
            ApprovalDecision(
                index=i,
                tool=action.tool,
                decision=decision,
                approval_id=approval_id,
                decided_by=by,
                note=note,
                final_args=final_args,
            )
        )
    meta["detail"] = {"decisions": [f"{o.index}:{o.decision}" for o in out]}
    return {"approvals": out}


@traced("execute")
def execute_node(state: CallState, meta: dict) -> dict:
    """Run ONLY actions that have an approved approval row. The tool server re-checks it too."""
    executed: list[ExecutedAction] = []
    for a in state.approvals:
        if a.decision == "reject" or a.final_args is None:
            continue
        action = state.proposed_actions[a.index]
        if deps.dry_run:  # eval mode: approval recorded, nothing written
            executed.append(
                ExecutedAction(
                    index=a.index,
                    tool=a.tool,
                    approval_id=a.approval_id,
                    ok=True,
                    result={"dry_run": True},
                    dry_run=True,
                )
            )
            continue
        res = WRITE_TOOLS[a.tool](
            **ARG_MODELS[a.tool].model_validate(a.final_args).model_dump(),
            evidence=action.evidence_quote,
            approval_id=a.approval_id,
            idempotency_key=f"{meta['run_id']}:{a.index}",
        )
        executed.append(
            ExecutedAction(
                index=a.index,
                tool=a.tool,
                approval_id=a.approval_id,
                ok=res["ok"],
                result=res.get("result"),
                error=res.get("error"),
            )
        )
    meta["detail"] = {"executed": [f"{e.tool}:{'ok' if e.ok else 'error'}" for e in executed]}
    return {"executed": executed}


@traced("store")
def store_node(state: CallState, meta: dict) -> dict:
    if state.summary is not None:
        with connect() as conn:
            conn.execute(
                "UPDATE calls SET summary=%s WHERE call_id=%s",
                (state.summary.summary, state.call_id),
            )
    return {}
