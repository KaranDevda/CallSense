"""HTTP API: start runs, stream their progress, review/approve actions, inspect traces and results."""

import json
import re
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ValidationError

from app.config import settings
from app.datagen.util import SYNTHETIC, read_json
from app.db import connect
from app.graph import runner
from app.graph.ingest import SAMPLES, ingest, store_call
from app.schemas.transcript import Transcript
from app.tracing import trace_rows

router = APIRouter()
RESULTS_DIR = Path(__file__).resolve().parents[2] / "eval" / "results"
CALL_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

# ---- tiny per-IP rate limit (in memory; fine for one process, documented as such) ----
_hits: dict[str, deque] = defaultdict(deque)
_lock = threading.Lock()


def rate_limit(ip: str) -> None:
    now = time.monotonic()
    with _lock:
        q = _hits[ip]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= settings.run_rate_per_min:
            raise HTTPException(429, "too many runs from this address; try again in a minute")
        q.append(now)


def daily_cap() -> None:
    with connect() as conn:
        n = conn.execute(
            "SELECT count(*) FROM runs WHERE created_at >= date_trunc('day', now())"
        ).fetchone()[0]
    if n >= settings.daily_run_cap:
        raise HTTPException(429, "daily run limit reached for this demo")


def known_call_ids() -> dict[str, Path]:
    out: dict[str, Path] = {}
    for d in (SYNTHETIC, SAMPLES):
        for p in sorted(d.glob("*.json")):
            if p.stem.startswith(("call_", "sample_")):  # skip report files like alignment_summary
                out[p.stem] = p
    return out


# ---- calls ----
@router.get("/calls")
def list_calls() -> list[dict]:
    files = known_call_ids()
    with connect() as conn:
        latest = {
            r[0]: r[1:]
            for r in conn.execute(
                "SELECT DISTINCT ON (call_id) call_id, run_id, status, "
                "result->'extraction'->>'intent', jsonb_array_length(COALESCE(result->'compliance','[]')), "
                "result->'summary'->>'sentiment_start', result->'summary'->>'sentiment_end' "
                "FROM runs ORDER BY call_id, created_at DESC"
            )
        }
        uploaded = {
            r[0]: (r[1], r[2])
            for r in conn.execute(
                "SELECT call_id, language, jsonb_array_length(transcript->'turns') FROM calls"
            )
        }
    rows = []
    for cid in sorted(set(files) | set(uploaded)):
        if cid in files:
            raw = read_json(files[cid])
            lang, turns = raw["language"], len(raw["turns"])
        else:
            lang, turns = uploaded[cid]
        run = latest.get(cid)
        rows.append(
            {
                "call_id": cid,
                "language": lang,
                "turns": turns,
                "source": "sample"
                if cid.startswith("sample_")
                else "upload"
                if cid not in files
                else "synthetic",
                "run": None
                if not run
                else {
                    "run_id": run[0],
                    "status": run[1],
                    "intent": run[2],
                    "flags": run[3],
                    "sentiment_start": run[4],
                    "sentiment_end": run[5],
                },
            }
        )
    return rows


@router.get("/calls/{call_id}")
def get_call(call_id: str) -> dict:
    if not CALL_ID.match(call_id):
        raise HTTPException(422, "bad call id")
    try:
        tr, customer_id = ingest(
            call_id, None
        )  # masked copy: what agents see and evidence quotes match
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    with connect() as conn:
        runs = conn.execute(
            "SELECT run_id, status, created_at FROM runs WHERE call_id=%s ORDER BY created_at DESC LIMIT 10",
            (call_id,),
        ).fetchall()
    return {
        "call_id": call_id,
        "customer_id": customer_id,
        "transcript": tr.model_dump(mode="json"),
        "runs": [{"run_id": r[0], "status": r[1], "created_at": r[2].isoformat()} for r in runs],
    }


# ---- runs ----
class StartRun(BaseModel):
    call_id: str | None = None
    transcript: Transcript | None = None  # upload (disabled in public demo mode)
    customer_id: str | None = None


@router.post("/runs", status_code=202)
def start_run(body: StartRun, request: Request, background: BackgroundTasks) -> dict:
    rate_limit(request.client.host if request.client else "unknown")
    daily_cap()
    if body.transcript is not None:
        if settings.public_demo:
            raise HTTPException(403, "uploads are disabled in the public demo; pick a sample call")
        if len(body.transcript.turns) > 90:
            raise HTTPException(422, "transcript too long (max 90 turns)")
        call_id = f"upload_{uuid.uuid4().hex[:8]}"
        store_call(body.transcript.model_copy(update={"call_id": call_id}), body.customer_id)
    elif body.call_id:
        if not CALL_ID.match(body.call_id):
            raise HTTPException(422, "bad call id")
        call_id = body.call_id
        if settings.public_demo and call_id not in known_call_ids():
            raise HTTPException(403, "public demo runs sample calls only")
    else:
        raise HTTPException(422, "give call_id or transcript")
    try:
        ingest(call_id, body.customer_id)  # fail fast (404) if the call does not exist
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    run_id = runner.create_run(call_id, body.customer_id)
    background.add_task(runner.execute_run, run_id)  # runs in a worker thread after the response
    return {"run_id": run_id, "call_id": call_id, "status": "running"}


def _run_or_404(run_id: str) -> dict:
    run = runner.get_run(run_id)
    if not run:
        raise HTTPException(404, "no such run")
    return run


@router.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    run = _run_or_404(run_id)
    result = run["result"] or {}
    run["pending_actions"] = (
        result.get("proposed_actions", []) if run["status"] == "awaiting_approval" else []
    )
    return run


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data, default=str)}\n\n"


@router.get("/runs/{run_id}/events")
def run_events(run_id: str) -> StreamingResponse:
    _run_or_404(run_id)

    def gen():
        seen: dict[int, str] = {}
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            for r in trace_rows(run_id):
                if seen.get(r["id"]) != r["status"]:
                    seen[r["id"]] = r["status"]
                    yield _sse(
                        {
                            "type": "node",
                            **{
                                k: r[k]
                                for k in (
                                    "node",
                                    "status",
                                    "latency_ms",
                                    "cost_inr",
                                    "tokens_in",
                                    "tokens_out",
                                    "prompt_version",
                                    "model",
                                )
                            },
                        }
                    )
            status = (runner.get_run(run_id) or {}).get("status")
            if status != "running":
                yield _sse({"type": "run", "status": status})
                return
            time.sleep(0.4)
        yield _sse({"type": "run", "status": "timeout"})

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/runs/{run_id}/trace")
def run_trace(run_id: str) -> dict:
    _run_or_404(run_id)
    rows = trace_rows(run_id)
    with connect() as conn:
        tool_rows = conn.execute(
            "SELECT t.tool, t.status, t.error_code, t.idempotency_key, t.created_at, a.decided_by "
            "FROM tool_calls t JOIN approvals a USING (approval_id) WHERE a.run_id=%s ORDER BY t.id",
            (run_id,),
        ).fetchall()
    return {
        "nodes": rows,
        "totals": {
            "cost_inr": sum(r["cost_inr"] for r in rows),
            "tokens_in": sum(r["tokens_in"] for r in rows),
            "tokens_out": sum(r["tokens_out"] for r in rows),
            "llm_calls": sum(r["llm_calls"] for r in rows),
        },
        "write_calls": [
            {
                "tool": r[0],
                "status": r[1],
                "error_code": r[2],
                "idempotency_key": r[3],
                "at": r[4].isoformat(),
                "approved_by": r[5],
            }
            for r in tool_rows
        ],
    }


WRITE_TABLES = {
    "tasks": "task_id, customer_id, title, due_at, priority, status, approval_id",
    "callbacks": "callback_id, customer_id, scheduled_for, reason, approval_id",
    "email_drafts": "draft_id, customer_id, subject, approval_id",
    "review_flags": "flag_id, call_id, rule_id, severity, approval_id",
}


@router.get("/runs/{run_id}/writes")
def run_writes(run_id: str) -> dict:
    """The CRM rows this run created (found through the run's approvals)."""
    _run_or_404(run_id)
    out: dict = {}
    with connect() as conn:
        for table, cols in WRITE_TABLES.items():
            cur = conn.execute(
                f"SELECT {cols} FROM {table} WHERE approval_id IN "
                "(SELECT approval_id FROM approvals WHERE run_id=%s) ORDER BY 1",
                (run_id,),
            )
            names = [d.name for d in cur.description]
            out[table] = [
                {
                    n: (v.isoformat() if isinstance(v, datetime) else v)
                    for n, v in zip(names, row, strict=True)
                }
                for row in cur.fetchall()
            ]
    return out


# ---- approvals ----
@router.get("/approvals/pending")
def pending_approvals() -> list[dict]:
    out = []
    for r in runner.list_runs("awaiting_approval"):
        run = runner.get_run(r["run_id"])
        res = run["result"] or {}
        out.append(
            {
                **r,
                "actions": res.get("proposed_actions", []),
                "rejected_by_guardrails": res.get("rejected_by_guardrails", []),
            }
        )
    return out


class DecisionBody(BaseModel):
    decisions: list[dict]


@router.post("/approvals/{run_id}")
def decide(run_id: str, body: DecisionBody) -> dict:
    run = _run_or_404(run_id)
    if run["status"] != "awaiting_approval":
        raise HTTPException(
            409, f"run is '{run['status']}', not awaiting approval (already decided?)"
        )
    try:
        status = runner.resume_run(run_id, body.decisions)
    except (ValueError, ValidationError) as e:
        raise HTTPException(422, str(e)[:300]) from e
    return {"run_id": run_id, "status": status}


# ---- evaluation results (read from committed files only) ----
@router.get("/results")
def results() -> dict:
    runs = []
    for p in sorted(RESULTS_DIR.glob("*/summary.json")):
        s = json.loads(p.read_text())
        agree = p.parent / "judge_agreement.json"
        s["judge_agreement"] = json.loads(agree.read_text()) if agree.exists() else None
        runs.append(s)
    return {"runs": runs, "generated_at": datetime.now(UTC).isoformat(timespec="seconds")}
