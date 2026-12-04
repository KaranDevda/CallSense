"""Start / resume / inspect runs. The Postgres checkpointer is what lets a paused run survive a restart:
all state lives in the DB, so any new process can resume a run by its run_id (= LangGraph thread_id)."""

import inspect
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from app.config import settings
from app.db import connect
from app.graph.build import build_graph
from app.graph.nodes import normalise_decisions
from app.schemas.state import CallState


def _state_types() -> list[tuple[str, str]]:
    """Every Pydantic class in app.schemas: the only types a checkpoint may rebuild (explicit allowlist,
    so a tampered checkpoint cannot make LangGraph import arbitrary classes)."""
    from app.schemas import actions, agents, analysis, scenario, state, transcript

    return [
        (m.__name__, name)
        for m in (actions, agents, analysis, scenario, state, transcript)
        for name, obj in vars(m).items()
        if inspect.isclass(obj) and issubclass(obj, BaseModel) and obj.__module__ == m.__name__
    ]


@contextmanager
def graph_app() -> Iterator:
    serde = JsonPlusSerializer(allowed_msgpack_modules=_state_types())
    # same connection settings PostgresSaver.from_conn_string uses, plus our serializer
    with psycopg.connect(
        settings.database_url, autocommit=True, prepare_threshold=0, row_factory=dict_row
    ) as conn:
        cp = PostgresSaver(conn, serde=serde)
        cp.setup()
        yield build_graph(cp)


def _cfg(run_id: str) -> dict:
    return {"configurable": {"thread_id": run_id}}


def _set_run(run_id: str, status: str, state: CallState | None = None, error: str | None = None):
    with connect() as conn:
        conn.execute(
            "UPDATE runs SET status=%s, error=%s, updated_at=now(), "
            "result=COALESCE(%s, result) WHERE run_id=%s",
            (status, error, Jsonb(state.model_dump(mode="json")) if state else None, run_id),
        )


def _drive(app, run_id: str, inp) -> str:
    """Run until the graph ends or pauses; update the runs row; return the status."""
    try:
        app.invoke(inp, _cfg(run_id))
    except Exception as e:  # noqa: BLE001 - any failure marks the run failed
        _set_run(run_id, "failed", error=f"{type(e).__name__}: {str(e)[:300]}")
        return "failed"
    snap = app.get_state(_cfg(run_id))
    state = CallState.model_validate(snap.values)
    status = "awaiting_approval" if snap.next else "completed"
    _set_run(run_id, status, state)
    return status


def create_run(call_id: str, customer_id: str | None = None, run_id: str | None = None) -> str:
    run_id = run_id or uuid.uuid4().hex[:12]
    with connect() as conn:
        conn.execute(
            "INSERT INTO runs (run_id, call_id, customer_id, status) VALUES (%s,%s,%s,'running')",
            (run_id, call_id, customer_id),
        )
    return run_id


def execute_run(run_id: str) -> str:
    """Do the work of a created run (the API calls this in a background thread)."""
    with connect() as conn:
        call_id, customer_id = conn.execute(
            "SELECT call_id, customer_id FROM runs WHERE run_id=%s", (run_id,)
        ).fetchone()
    with graph_app() as app:
        return _drive(app, run_id, {"call_id": call_id, "customer_id": customer_id})


def start_run(call_id: str, customer_id: str | None = None) -> tuple[str, str]:
    run_id = create_run(call_id, customer_id)
    return run_id, execute_run(run_id)


def pending_actions(run_id: str) -> list[dict] | None:
    """The actions a paused run is waiting on (None if it is not paused)."""
    with graph_app() as app:
        snap = app.get_state(_cfg(run_id))
        for t in snap.tasks:
            for i in t.interrupts:
                return i.value["actions"]
    return None


def resume_run(run_id: str, decisions: list[dict]) -> str:
    with graph_app() as app:
        snap = app.get_state(_cfg(run_id))
        if not snap.next:
            raise ValueError("run is not waiting for approval")
        normalise_decisions(decisions, len(CallState.model_validate(snap.values).proposed_actions))
        return _drive(app, run_id, Command(resume=decisions))


def get_run(run_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT run_id, call_id, customer_id, status, error, result, created_at FROM runs "
            "WHERE run_id=%s",
            (run_id,),
        ).fetchone()
    if not row:
        return None
    keys = ("run_id", "call_id", "customer_id", "status", "error", "result", "created_at")
    d = dict(zip(keys, row, strict=True))
    d["created_at"] = d["created_at"].isoformat()
    return d


def list_runs(status: str | None = None) -> list[dict]:
    q = "SELECT run_id, call_id, status, created_at FROM runs"
    args: tuple = ()
    if status:
        q, args = q + " WHERE status=%s", (status,)
    with connect() as conn:
        rows = conn.execute(q + " ORDER BY created_at DESC LIMIT 200", args).fetchall()
    return [
        {"run_id": r[0], "call_id": r[1], "status": r[2], "created_at": r[3].isoformat()}
        for r in rows
    ]
