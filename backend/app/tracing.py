"""Step-level trace rows in Postgres: node, prompt version, model, tokens, cost, latency."""

import time
from collections.abc import Callable

from langchain_core.runnables import RunnableConfig
from langgraph.errors import GraphBubbleUp
from psycopg.types.json import Jsonb

from app.db import connect
from app.llm import track
from app.schemas.state import CallState


def _start(run_id: str, node: str) -> int:
    with connect() as conn:
        return conn.execute(
            "INSERT INTO traces (run_id, node, status) VALUES (%s,%s,'running') RETURNING id",
            (run_id, node),
        ).fetchone()[0]


def _finish(trace_id: int, status: str, t0: float, usage: list[dict], meta: dict) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE traces SET status=%s, finished_at=now(), latency_ms=%s, prompt_version=%s, model=%s, "
            "tokens_in=%s, tokens_out=%s, cost_inr=%s, llm_calls=%s, detail=%s WHERE id=%s",
            (
                status,
                int((time.perf_counter() - t0) * 1000),
                meta.get("prompt_version"),
                meta.get("model"),
                sum(u["tokens_in"] for u in usage),
                sum(u["tokens_out"] for u in usage),
                sum(u["cost_inr"] for u in usage),
                len(usage),
                Jsonb(
                    {
                        **(meta.get("detail") or {}),
                        "llm_latency_s": round(sum(u["latency_s"] for u in usage), 3),
                        "retries": sum(max(u["attempts"] - 1, 0) for u in usage),
                    }
                ),
                trace_id,
            ),
        )


def traced(node: str) -> Callable:
    """Wrap a graph node `fn(state, meta) -> update`. The node fills `meta` (prompt_version, model,
    detail, error); the wrapper times it and sums every model call made inside it."""

    def deco(fn: Callable) -> Callable:
        def wrapper(state: CallState, config: RunnableConfig):
            run_id = config["configurable"]["thread_id"]
            trace_id = _start(run_id, node)
            t0, meta = time.perf_counter(), {"run_id": run_id}
            with track() as usage:
                try:
                    update = fn(state, meta)
                except GraphBubbleUp:  # an interrupt (waiting for a human) is not a failure
                    meta["detail"] = {"waiting_for_human": True}
                    _finish(trace_id, "ok", t0, usage, meta)
                    raise
                except Exception as e:
                    meta["detail"] = {"error": f"{type(e).__name__}: {e}"}
                    _finish(trace_id, "error", t0, usage, meta)
                    raise
            _finish(trace_id, "error" if meta.get("error") else "ok", t0, usage, meta)
            return update

        wrapper.__name__ = (
            node  # explicit signature on purpose: LangGraph reads it to pass `config`
        )
        return wrapper

    return deco


def trace_rows(run_id: str) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, node, status, prompt_version, model, tokens_in, tokens_out, cost_inr, llm_calls, "
            "started_at, finished_at, latency_ms, detail FROM traces WHERE run_id=%s ORDER BY id",
            (run_id,),
        ).fetchall()
    keys = [
        "id",
        "node",
        "status",
        "prompt_version",
        "model",
        "tokens_in",
        "tokens_out",
        "cost_inr",
        "llm_calls",
        "started_at",
        "finished_at",
        "latency_ms",
        "detail",
    ]
    out = []
    for r in rows:
        d = dict(zip(keys, r, strict=True))
        d["cost_inr"] = float(d["cost_inr"])
        d["started_at"] = d["started_at"].isoformat()
        d["finished_at"] = d["finished_at"].isoformat() if d["finished_at"] else None
        out.append(d)
    return out
