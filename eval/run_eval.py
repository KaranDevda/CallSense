"""Score one configuration on a dataset split.

  cd backend && uv run python ../eval/run_eval.py ../eval/configs/e2_multi_agent_haiku_mix.yaml --yes
  ... --split test --final --yes      # the frozen test set: ONLY for reported results

Approvals are auto-recorded as 'eval' and no CRM write is executed (deps.dry_run). Results:
eval/results/<config>_<split>/{summary.json, per_call.csv, predictions.json, config.yaml}
"""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "eval"))

import metrics
import pandas as pd
import yaml
from judge import judge_summary, key_facts

from app.agents.evidence import quote_at
from app.agents.planner import read_context
from app.agents.single_prompt import run_single_prompt
from app.config import settings
from app.datagen import split as split_mod
from app.datagen.util import GOLD, read_json
from app.graph import guardrails, runner
from app.graph.deps import deps
from app.graph.ingest import ingest
from app.llm import track
from app.schemas.state import CallState
from app.tracing import trace_rows

RESULTS = ROOT / "eval" / "results"
ALIASES = {
    "sonnet": lambda: settings.model_sonnet,
    "haiku": lambda: settings.model_haiku,
}
AGENT_NODES = ("triage", "extractor", "compliance", "summary", "planner")


def load_config(path: str | Path) -> dict:
    cfg = yaml.safe_load(Path(path).read_text())
    if cfg["kind"] not in ("multi_agent", "single_prompt"):
        raise SystemExit(f"unknown kind {cfg['kind']}")
    cfg["models"] = {k: ALIASES.get(v, lambda v=v: v)() for k, v in cfg.get("models", {}).items()}
    return cfg


def apply_config(cfg: dict) -> None:
    deps.models = {k: v for k, v in cfg["models"].items() if k != "single"}
    deps.verify_evidence = cfg.get("verify_evidence", True)
    deps.include_examples = cfg.get("include_examples", True)
    deps.dry_run = True


def critical_path_latency(rows: list[dict]) -> float:
    """LLM time along the critical path: triage, then the slowest parallel specialist, then planner.
    Uses the ORIGINAL call latencies (so re-scoring from cache is honest); ignores DB time and human wait."""
    lat = {r["node"]: (r["detail"] or {}).get("llm_latency_s", 0.0) for r in rows}
    parallel = max((lat.get(n, 0.0) for n in ("extractor", "compliance", "summary")), default=0.0)
    return lat.get("triage", 0.0) + parallel + lat.get("planner", 0.0)


def predict_multi(call_id: str) -> dict:
    run_id, status = runner.start_run(call_id)
    if status == "awaiting_approval":
        n = len(runner.pending_actions(run_id) or [])
        decisions = [{"index": i, "decision": "approve", "decided_by": "eval"} for i in range(n)]
        status = runner.resume_run(run_id, decisions)
    run = runner.get_run(run_id)
    if status == "failed" or not run["result"]:
        return {
            "call_id": call_id,
            "failed": run["error"] or "run failed",
            "transcript": None,
        }
    st = CallState.model_validate(run["result"])
    rows = trace_rows(run_id)
    ran = [r for r in rows if r["node"] in AGENT_NODES and not (r["detail"] or {}).get("skipped")]
    return {
        "call_id": call_id,
        "transcript": st.transcript.model_dump(mode="json"),
        "intent": st.extraction.intent if st.extraction else None,
        "secondary_intent": st.extraction.secondary_intent if st.extraction else None,
        "entities": st.extraction.entities.model_dump() if st.extraction else {},
        "flags": [f.model_dump(mode="json") for f in st.compliance],
        "actions": [{"tool": a.tool, "args": a.args} for a in st.proposed_actions],
        "rejected": [
            {"code": r.code, "tool": r.action.tool, "args": r.action.args}
            for r in st.rejected_by_guardrails
        ],
        "summary": st.summary.summary if st.summary else None,
        "evid_dropped": len(st.dropped),
        "agent_calls": len(ran),
        "agent_failures": len(st.errors),
        "errors": st.errors,
        "retries": sum((r["detail"] or {}).get("retries", 0) for r in rows),
        "cost_inr": sum(r["cost_inr"] for r in rows),
        "latency_s": critical_path_latency(rows),
    }


def predict_single(call_id: str, cfg: dict) -> dict:
    tr, cust = ingest(call_id, None)
    ctx = read_context(cust)
    pred = {
        "call_id": call_id,
        "transcript": tr.model_dump(mode="json"),
        "agent_calls": 1,
    }
    with track() as usage:
        try:
            run = run_single_prompt(
                tr,
                call_id=call_id,
                customer_id=cust,
                client=deps.client,
                cache_dir=deps.cache_dir,
                prepared=True,
                model=cfg["models"].get("single"),
                verify_evidence=cfg.get("verify_evidence", True),
            )
        except ValueError as e:  # failed validation after the retry
            pred.update(failed=str(e)[:200], agent_failures=1, errors=[str(e)[:200]], retries=1)
            return pred
    out = run.output
    accepted, rejected = guardrails.check_actions(
        out.proposed_actions,
        tr,
        call_id=call_id,
        customer_id=cust,
        open_tasks=ctx["open_tasks"],
        open_tickets=(ctx["customer"] or {}).get("open_tickets", []),
    )
    pred.update(
        intent=out.extraction.intent,
        secondary_intent=out.extraction.secondary_intent,
        entities=out.extraction.entities.model_dump(),
        flags=[f.model_dump(mode="json") for f in out.compliance],
        actions=[{"tool": a.tool, "args": a.args} for a in accepted],
        rejected=[{"code": r.code, "tool": r.action.tool, "args": r.action.args} for r in rejected],
        summary=out.summary.summary,
        evid_dropped=len(run.dropped),
        agent_failures=0,
        errors=[],
        retries=sum(max(u["attempts"] - 1, 0) for u in usage),
        cost_inr=sum(u["cost_inr"] for u in usage),
        latency_s=sum(u["latency_s"] for u in usage),
    )
    return pred


def score(pred: dict, gold: dict, language: str) -> dict:
    """One flat row of counts for one call (the unit every metric is built from)."""
    row: dict = {
        "call_id": pred["call_id"],
        "language": language,
        "tricky": gold.get("tricky") or "",
        "gold_intent": gold["intent"],
        "pred_intent": pred.get("intent"),
        "failed": pred.get("failed", ""),
        "cost_inr": pred.get("cost_inr", 0.0),
        "latency_s": pred.get("latency_s", 0.0),
        "retries": pred.get("retries", 0),
        "agent_calls": pred.get("agent_calls", 0),
        "agent_failures": pred.get("agent_failures", 0),
        "evid_dropped": pred.get("evid_dropped", 0),
        "guardrail_rejected": len(pred.get("rejected", [])),
    }
    ent = metrics.entity_counts(pred.get("entities") or {}, gold["entities"])
    for f, (tp, fp, fn) in ent.items():
        row.update({f"{f}_tp": tp, f"{f}_fp": fp, f"{f}_fn": fn})
    for k, i in (("tp", 0), ("fp", 1), ("fn", 2)):
        row[f"ent_{k}"] = sum(v[i] for v in ent.values())
    pred_rules = {f["rule_id"] for f in pred.get("flags", [])}
    gold_rules = {v["rule_id"] for v in gold.get("violations", [])}
    rc = metrics.rule_counts(pred_rules, gold_rules)
    row.update(
        comp_tp=sum(v[0] for v in rc.values()),
        comp_fp=sum(v[1] for v in rc.values()),
        comp_fn=sum(v[2] for v in rc.values()),
        crit_tp=sum(v[0] for r, v in rc.items() if r in metrics.CRITICAL_RULES),
        crit_fn=sum(v[2] for r, v in rc.items() if r in metrics.CRITICAL_RULES),
    )
    row["comp_rules_missed"] = " ".join(r for r, v in rc.items() if v[2])
    row["comp_rules_false"] = " ".join(r for r, v in rc.items() if v[1])
    tr = pred.get("transcript")
    if tr:
        from app.schemas.transcript import Transcript

        t = Transcript.model_validate(tr)
        flags = pred.get("flags", [])
        row["evid_total"] = len(flags)
        row["evid_valid"] = sum(quote_at(t, f["turn_index"], f["evidence_quote"]) for f in flags)
    else:
        row["evid_total"] = row["evid_valid"] = 0
    tp, fp, fn, missed = metrics.action_counts(pred.get("actions", []), gold["expected_actions"])
    row.update(act_tp=tp, act_fp=fp, act_fn=fn)
    row["overblocked"] = int(
        any(
            metrics.action_matches(
                {"tool": r["tool"], "args": r["args"]}, gold["expected_actions"][i]
            )
            for r in pred.get("rejected", [])
            for i in missed
        )
    )
    row["tags"] = " ".join(metrics.error_tags(row))
    return row


def add_judge(pred: dict, row: dict, gold: dict) -> None:
    """Judge the summary (Sonnet). Judge cost is eval overhead and is NOT part of cost_inr."""
    if not pred.get("summary") or not pred.get("transcript"):
        row.update(claims=0, supported_claims=0, facts_total=0, facts_included=0)
        return
    from app.schemas.transcript import Transcript

    facts = key_facts(gold)
    v = judge_summary(
        pred["summary"],
        Transcript.model_validate(pred["transcript"]),
        facts,
        client=deps.client,
        cache_dir=deps.cache_dir,
    )
    row.update(
        claims=len(v.claims),
        supported_claims=sum(c.supported for c in v.claims),
        facts_total=len(v.facts),
        facts_included=sum(f.included for f in v.facts),
    )
    pred["judge_all_supported"] = v.all_supported
    pred["judge"] = v.model_dump(mode="json")


def evaluate(cfg: dict, ids: list[str], gold_of, *, judge: bool = True, workers: int = 1):
    apply_config(cfg)

    def one(cid: str):
        gold = gold_of(cid)
        pred = predict_single(cid, cfg) if cfg["kind"] == "single_prompt" else predict_multi(cid)
        lang = (pred.get("transcript") or {}).get("language", "")
        row = score(pred, gold, lang)
        if judge:
            add_judge(pred, row, gold)
        return pred, row

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(one, ids))
    return [p for p, _ in results], [r for _, r in results]


def summarise(rows: list[dict]) -> dict:
    out = {"overall": metrics.aggregate(rows)}
    out["by_language"] = {
        lang: metrics.aggregate([r for r in rows if r["language"] == lang])
        for lang in sorted({r["language"] for r in rows if r["language"]})
    }
    out["tricky_subset"] = metrics.aggregate([r for r in rows if r["tricky"]])
    out["clean_subset"] = metrics.aggregate([r for r in rows if not r["tricky"]])
    tags: dict[str, int] = {}
    for r in rows:
        for t in r["tags"].split():
            tags[t] = tags.get(t, 0) + 1
    out["error_tag_counts"] = tags
    return out


class CacheOnlyClient:
    """--cache-only: any cache miss would need a real call; count it and refuse to publish partial numbers."""

    def __init__(self):
        self.misses = 0
        self.messages = self

    def create(self, **_):
        self.misses += 1
        raise RuntimeError("cache miss in --cache-only mode")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--split", choices=["dev", "test"], default="dev")
    ap.add_argument("--final", action="store_true", help="required to touch the frozen test split")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--cache-only", action="store_true", help="never call the API; fail on misses")
    ap.add_argument("--yes", action="store_true", help="confirm you accept the API cost")
    a = ap.parse_args()

    if a.split == "test" and not a.final:
        raise SystemExit("refusing to run on the test split without --final")
    split_file = split_mod.SPLIT_FILE
    if not split_file.exists():
        raise SystemExit(
            "data/gold/split.json missing: finish Phase 1 (150 verified gold labels) first"
        )
    if a.split == "test" and not split_mod.check():
        raise SystemExit("TEST SET CHANGED - hash mismatch with split.json; refusing to run")
    ids = read_json(split_file)[a.split][: a.limit]
    cfg = load_config(a.config)
    n_calls = len(ids) * (6 if cfg["kind"] == "multi_agent" else 2)
    print(
        f"{cfg['name']} on {a.split}: {len(ids)} calls, up to ~{n_calls} model calls (cached ones are free)"
    )
    if not a.yes:
        raise SystemExit("re-run with --yes to start (this may spend API money)")
    if a.cache_only:
        deps.client = CacheOnlyClient()
    elif settings.llm_provider == "openai_compat" and not settings.llm_api_key:
        raise SystemExit("LLM_API_KEY is empty (put it in .env), or use --cache-only")
    elif settings.llm_provider != "openai_compat" and not settings.anthropic_api_key:
        raise SystemExit("ANTHROPIC_API_KEY is empty (put it in .env), or use --cache-only")

    t0 = time.time()
    preds, rows = evaluate(
        cfg,
        ids,
        lambda cid: read_json(GOLD / f"{cid}.json"),
        judge=not a.no_judge,
        workers=a.workers,
    )
    if a.cache_only and deps.client.misses:
        raise SystemExit(
            f"{deps.client.misses} cache misses: results would be partial, not written"
        )
    out_dir = RESULTS / f"{cfg['name']}_{a.split}"
    out_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out_dir / "per_call.csv", index=False)
    (out_dir / "predictions.json").write_text(
        json.dumps({p["call_id"]: p for p in preds}, ensure_ascii=False, indent=1)
    )
    (out_dir / "config.yaml").write_text(Path(a.config).read_text())
    summary = {
        "run": out_dir.name,
        "config": cfg,
        "split": a.split,
        "final": a.final,
        "test_hash": read_json(split_file)["test_hash"],
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "wall_seconds": round(time.time() - t0, 1),
        **summarise(rows),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    print("wrote", out_dir)


if __name__ == "__main__":
    main()
