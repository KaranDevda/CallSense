"""Pure scoring functions: prediction + gold in, counts out. No model calls, no DB.

Every metric is built from per-call COUNTS (tp/fp/fn) so the same numbers can be re-aggregated
for any subset (a language, the tricky calls) from per_call.csv without re-running anything."""

import re
import statistics

from sklearn.metrics import f1_score

ENTITY_FIELDS = (
    "order_id",
    "amount",
    "product",
    "callback_time",
    "refund_promise_days",
)
CRITICAL_RULES = {"R1", "R7"}


def _phrase(s) -> str:
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def norm_entity(field: str, v):
    """Normalise one entity value so equal facts compare equal (None stays None)."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if field in ("amount", "refund_promise_days"):
        try:
            return int(float(str(v).replace(",", "").strip()))
        except ValueError:
            return _phrase(v)
    if field == "order_id":
        return re.sub(r"\D", "", str(v)) or _phrase(v)  # ids are strings of digits
    return _phrase(v)  # product, callback_time: compared as phrases


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p and r else (0.0 if (p is not None or r is not None) else None)
    return {"precision": p, "recall": r, "f1": f}


def entity_counts(pred: dict, gold: dict) -> dict[str, tuple[int, int, int]]:
    """Per field (tp, fp, fn). gold None & pred None is a true negative and counts nowhere."""
    out = {}
    for f in ENTITY_FIELDS:
        g, p = norm_entity(f, gold.get(f)), norm_entity(f, pred.get(f))
        if g is None and p is None:
            out[f] = (0, 0, 0)
        elif g == p:
            out[f] = (1, 0, 0)
        elif p is None:
            out[f] = (0, 0, 1)
        elif g is None:
            out[f] = (0, 1, 0)
        else:
            out[f] = (0, 1, 1)
    return out


def rule_counts(pred_rules: set[str], gold_rules: set[str]) -> dict[str, tuple[int, int, int]]:
    """Per rule (tp, fp, fn), judged per call: did the call get flagged for this rule or not."""
    out = {}
    for r in sorted(pred_rules | gold_rules):
        out[r] = (
            int(r in pred_rules and r in gold_rules),
            int(r in pred_rules - gold_rules),
            int(r in gold_rules - pred_rules),
        )
    return out


def _arg_text(args: dict) -> str:
    return " ".join(str(v) for v in args.values())


def action_matches(pred: dict, gold: dict) -> bool:
    """Same tool AND the gold action's key argument fits: order_id appears in the predicted args,
    rule_id equals. callback_time/topic are not compared (a predicted time is an ISO datetime, the gold
    one a spoken phrase) - so a callback matches on tool name alone. Known limitation, see decisions."""
    if pred["tool"] != gold["tool"]:
        return False
    key = gold.get("key_args", {})
    if "order_id" in key and key["order_id"] not in _arg_text(pred.get("args", {})):
        return False
    return not ("rule_id" in key and pred.get("args", {}).get("rule_id") != key["rule_id"])


def action_counts(pred: list[dict], gold: list[dict]) -> tuple[int, int, int, list[int]]:
    """Greedy one-to-one matching. Returns tp, fp, fn and the indexes of unmatched gold actions."""
    used: set[int] = set()
    tp = 0
    for p in pred:
        hit = next(
            (i for i, g in enumerate(gold) if i not in used and action_matches(p, g)),
            None,
        )
        if hit is not None:
            used.add(hit)
            tp += 1
    missed = [i for i in range(len(gold)) if i not in used]
    return tp, len(pred) - tp, len(missed), missed


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    xs = sorted(values)
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def _sum(rows: list[dict], col: str) -> float:
    return sum(float(r.get(col) or 0) for r in rows)


def aggregate(rows: list[dict]) -> dict:
    """Turn per-call rows into the headline metrics. Works on any subset of rows."""
    n = len(rows)
    if n == 0:
        return {"n_calls": 0}
    out: dict = {"n_calls": n}
    y_true = [r["gold_intent"] for r in rows]
    y_pred = [r["pred_intent"] or "none" for r in rows]
    out["intent_accuracy"] = sum(a == b for a, b in zip(y_true, y_pred, strict=True)) / n
    out["intent_macro_f1"] = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    tp, fp, fn = (_sum(rows, f"ent_{k}") for k in ("tp", "fp", "fn"))
    out["entity_f1"] = prf(int(tp), int(fp), int(fn))["f1"]
    out["entity_by_field"] = {
        f: prf(
            int(_sum(rows, f"{f}_tp")),
            int(_sum(rows, f"{f}_fp")),
            int(_sum(rows, f"{f}_fn")),
        )["f1"]
        for f in ENTITY_FIELDS
    }
    c = prf(
        int(_sum(rows, "comp_tp")),
        int(_sum(rows, "comp_fp")),
        int(_sum(rows, "comp_fn")),
    )
    out.update({f"compliance_{k}": v for k, v in c.items()})
    crit = prf(int(_sum(rows, "crit_tp")), 0, int(_sum(rows, "crit_fn")))
    out["critical_recall"] = crit["recall"]
    out["critical_violations_in_gold"] = int(_sum(rows, "crit_tp") + _sum(rows, "crit_fn"))
    ev_total = _sum(rows, "evid_total")
    out["evidence_validity"] = _sum(rows, "evid_valid") / ev_total if ev_total else None
    out["evidence_dropped"] = int(_sum(rows, "evid_dropped"))
    a = prf(int(_sum(rows, "act_tp")), int(_sum(rows, "act_fp")), int(_sum(rows, "act_fn")))
    out.update({f"action_{k}": v for k, v in a.items()})
    out["guardrail_rejected"] = int(_sum(rows, "guardrail_rejected"))
    claims = _sum(rows, "claims")
    out["summary_faithfulness"] = _sum(rows, "supported_claims") / claims if claims else None
    facts = _sum(rows, "facts_total")
    out["summary_coverage"] = _sum(rows, "facts_included") / facts if facts else None
    agent_calls = _sum(rows, "agent_calls")
    out["schema_valid_rate"] = (
        1 - _sum(rows, "agent_failures") / agent_calls if agent_calls else None
    )
    out["llm_retries"] = int(_sum(rows, "retries"))
    costs = [float(r["cost_inr"]) for r in rows]
    lats = [float(r["latency_s"]) for r in rows]
    out["cost_inr_per_call"] = statistics.fmean(costs)
    out["latency_p50_s"] = percentile(lats, 0.5)
    out["latency_p95_s"] = percentile(lats, 0.95)
    return out


def error_tags(row: dict) -> list[str]:
    """Automatic tags for a failed call. 'judge_error' and 'bad_gold_label' can only be set by a human."""
    tags = []
    if row["pred_intent"] != row["gold_intent"]:
        tags.append("wrong_intent")
    if row["ent_fp"] or row["ent_fn"]:
        tags.append("extraction_miss")
    if row["comp_fn"]:
        tags.append("missed_violation")
    if row["comp_fp"]:
        tags.append("false_violation")
    if row["act_fp"] or row["act_fn"]:
        tags.append("wrong_action")
    if row.get("overblocked"):
        tags.append("guardrail_over_blocking")
    return tags
