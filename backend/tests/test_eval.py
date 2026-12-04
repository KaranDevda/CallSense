import json
import sys
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parents[2] / "eval"
sys.path.insert(0, str(EVAL_DIR))

import judge as judge_mod
import metrics as m
import run_eval

from app.graph.deps import Deps, deps
from tests.fakes import RoutedClient
from tests.test_graph import (
    CALLBACK,
    COMPLIANCE,
    EXTRACT,
    FLAG,
    SUMMARY,
    TASK,
    TR,
    TRIAGE,
    env,  # noqa: F401  (fixture)
    planner,
)


# ---- pure metrics ----
def test_entity_normalisation_and_counts():
    gold = {"order_id": "45821", "amount": 1299, "product": "Earbuds", "callback_time": None}
    pred = {"order_id": "45821", "amount": "1,299", "product": " earbuds ", "callback_time": "kal"}
    c = m.entity_counts(pred, gold)
    assert c["order_id"] == (1, 0, 0) and c["amount"] == (1, 0, 0) and c["product"] == (1, 0, 0)
    assert c["callback_time"] == (0, 1, 0)  # predicted something that is not in gold
    assert c["refund_promise_days"] == (0, 0, 0)  # both None: true negative
    assert m.entity_counts({"amount": 5}, {"amount": 6})["amount"] == (0, 1, 1)
    assert m.entity_counts({}, {"amount": 6})["amount"] == (0, 0, 1)


def test_rule_counts_and_prf():
    rc = m.rule_counts({"R1", "R5"}, {"R1", "R7"})
    assert rc == {"R1": (1, 0, 0), "R5": (0, 1, 0), "R7": (0, 0, 1)}
    assert m.prf(8, 2, 2) == {"precision": 0.8, "recall": 0.8, "f1": pytest.approx(0.8)}
    assert m.prf(0, 0, 0)["f1"] is None


def test_action_matching_uses_tool_and_key_arg():
    gold = [
        {"tool": "create_task", "key_args": {"order_id": "45821", "topic": "refund"}},
        {"tool": "flag_call_for_review", "key_args": {"rule_id": "R1"}},
        {"tool": "schedule_callback", "key_args": {"callback_time": "kal shaam 6 baje"}},
    ]
    pred = [
        {"tool": "create_task", "args": {"title": "Refund for order 45821"}},
        {"tool": "flag_call_for_review", "args": {"rule_id": "R5"}},  # wrong rule
        {"tool": "schedule_callback", "args": {"when": "2099-01-01T18:00:00"}},
        {"tool": "draft_email", "args": {"subject": "x"}},  # not in gold
    ]
    tp, fp, fn, missed = m.action_counts(pred, gold)
    assert (tp, fp, fn, missed) == (2, 2, 1, [1])
    other_order = [{"tool": "create_task", "args": {"title": "order 99999"}}]
    assert m.action_counts(other_order, gold[:1])[0] == 0


def test_percentile_and_aggregate_subset():
    assert m.percentile([1, 2, 3, 4], 0.5) == 2.5 and m.percentile([], 0.5) is None

    def row(i, ok, lang, cost):
        base = dict.fromkeys(
            [
                "ent_tp",
                "ent_fp",
                "ent_fn",
                "comp_tp",
                "comp_fp",
                "comp_fn",
                "crit_tp",
                "crit_fn",
                "act_tp",
                "act_fp",
                "act_fn",
                "evid_total",
                "evid_valid",
                "evid_dropped",
                "guardrail_rejected",
                "claims",
                "supported_claims",
                "facts_total",
                "facts_included",
                "agent_calls",
                "agent_failures",
                "retries",
            ],
            0,
        )
        return {
            **base,
            "gold_intent": "refund_status",
            "pred_intent": "refund_status" if ok else "x",
            "cost_inr": cost,
            "latency_s": 2.0 + i,
            "language": lang,
            "ent_tp": 1,
            "crit_tp": 1,
            "claims": 4,
            "supported_claims": 3,
            "agent_calls": 5,
        }

    rows = [row(0, True, "hindi", 1.0), row(1, False, "english", 3.0)]
    a = m.aggregate(rows)
    assert a["intent_accuracy"] == 0.5 and a["cost_inr_per_call"] == 2.0
    assert a["summary_faithfulness"] == 0.75 and a["schema_valid_rate"] == 1.0
    assert a["critical_recall"] == 1.0
    assert m.aggregate([r for r in rows if r["language"] == "hindi"])["intent_accuracy"] == 1.0


# ---- judge ----
def test_judge_verdict_and_key_facts(tmp_path):
    verdict = {
        "claims": [
            {"claim": "refund pending", "supported": True},
            {"claim": "agent apologised", "supported": False, "reason": "no"},
        ],
        "facts": [{"fact": "order id 45821", "included": True}],
    }
    v = judge_mod.judge_summary(
        "s", TR, ["order id 45821"], client=_JudgeClient(verdict), cache_dir=tmp_path
    )
    assert not v.all_supported and len(v.claims) == 2
    facts = judge_mod.key_facts(
        {"entities": {"order_id": "1", "amount": 5, "callback_time": "kal"}}
    )
    assert facts == ["order id 1", "amount Rs 5", "agent promised a callback: kal"]


class _JudgeClient(RoutedClient):
    def __init__(self, verdict):
        super().__init__(single="")
        self.verdict = verdict

    def create(self, **kw):
        self.replies["single"] = self.verdict
        self.PHRASES = {"single": "strict fact-checker"}
        return super().create(**kw)


# ---- end to end (fake model, real graph + DB) ----
GOLD = {
    "call_id": "call_1",
    "intent": "refund_status",
    "tricky": None,
    "entities": {
        "order_id": "45821",
        "amount": 1299,
        "product": None,
        "callback_time": "kal shaam 6 baje",
        "refund_promise_days": None,
    },
    "violations": [{"rule_id": "R1", "evidence_quote": "aapka OTP bata dijiye", "turn_index": 2}],
    "expected_actions": [
        {"tool": "flag_call_for_review", "key_args": {"rule_id": "R1"}},
        {"tool": "schedule_callback", "key_args": {"callback_time": "kal shaam 6 baje"}},
    ],
}


def _client(judge_reply):
    c = RoutedClient(
        triage=TRIAGE,
        extractor=EXTRACT,
        compliance=COMPLIANCE,
        summary=SUMMARY,
        planner=planner(FLAG, CALLBACK, TASK),
        single={
            "extraction": EXTRACT,
            "summary": SUMMARY,
            "compliance": COMPLIANCE["flags"],
            "proposed_actions": [FLAG, CALLBACK],
        },
    )
    c.PHRASES = {**c.PHRASES, "judge": "strict fact-checker"}
    c.replies["judge"] = judge_reply
    return c


JUDGE = {
    "claims": [{"claim": "a", "supported": True}, {"claim": "b", "supported": True}],
    "facts": [{"fact": "order id", "included": True}, {"fact": "amount", "included": False}],
}


@pytest.fixture
def eval_env(env):  # noqa: F811
    saved = Deps(**deps.__dict__)
    deps.client = _client(JUDGE)
    yield env
    deps.__dict__.update(saved.__dict__)


@pytest.mark.parametrize("cfg_file", ["e2_multi_agent_haiku_mix", "e0_single_prompt"])
def test_evaluate_scores_a_call_and_writes_nothing_to_crm(eval_env, cfg_file):
    cfg = run_eval.load_config(EVAL_DIR / "configs" / f"{cfg_file}.yaml")
    preds, rows = run_eval.evaluate(cfg, ["call_1"], lambda _: GOLD)
    r = rows[0]
    assert r["pred_intent"] == "refund_status" and r["language"] == "hinglish"
    assert (r["comp_tp"], r["comp_fp"], r["comp_fn"], r["crit_tp"]) == (1, 0, 0, 1)
    assert r["act_tp"] == 2 and r["act_fn"] == 0
    assert r["ent_tp"] == 3 and r["ent_fn"] == 0
    assert r["claims"] == 2 and r["supported_claims"] == 2 and r["facts_included"] == 1
    assert r["cost_inr"] > 0 and r["evid_valid"] == r["evid_total"] == 1
    assert preds[0]["judge_all_supported"] is True
    with (
        eval_env() as conn
    ):  # dry run: approvals recorded for multi-agent, no CRM rows ever written
        for t in ("tasks", "callbacks", "review_flags"):
            assert conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0] == 0


def test_multi_agent_eval_records_eval_approvals(eval_env):
    cfg = run_eval.load_config(EVAL_DIR / "configs" / "e2_multi_agent_haiku_mix.yaml")
    run_eval.evaluate(cfg, ["call_1"], lambda _: GOLD, judge=False)
    with eval_env() as conn:
        rows = conn.execute("SELECT DISTINCT decided_by, status FROM approvals").fetchall()
    assert rows == [("eval", "approved")]


def test_ablation_flags_reach_the_agents(eval_env):
    fake = {
        "flags": [
            *COMPLIANCE["flags"],
            {**COMPLIANCE["flags"][0], "rule_id": "R5", "evidence_quote": "made up"},
        ]
    }
    deps.client = _client(JUDGE)
    deps.client.replies["compliance"] = fake
    cfg = run_eval.load_config(EVAL_DIR / "configs" / "e3_no_evidence_verification.yaml")
    _, rows = run_eval.evaluate(cfg, ["call_1"], lambda _: GOLD, judge=False)
    assert rows[0]["comp_fp"] == 1 and rows[0]["evid_valid"] == 1 and rows[0]["evid_total"] == 2
    cfg = run_eval.load_config(EVAL_DIR / "configs" / "e2_multi_agent_haiku_mix.yaml")
    _, rows = run_eval.evaluate(cfg, ["call_1"], lambda _: GOLD, judge=False)
    assert rows[0]["comp_fp"] == 0 and rows[0]["evid_dropped"] == 1


def test_summarise_groups_and_tags(eval_env):
    cfg = run_eval.load_config(EVAL_DIR / "configs" / "e2_multi_agent_haiku_mix.yaml")
    _, rows = run_eval.evaluate(
        cfg, ["call_1"], lambda _: {**GOLD, "tricky": "near_violation"}, judge=False
    )
    s = run_eval.summarise(rows)
    assert s["by_language"]["hinglish"]["n_calls"] == 1 and s["tricky_subset"]["n_calls"] == 1
    assert s["clean_subset"]["n_calls"] == 0
    wrong = run_eval.score({**_pred_stub(), "intent": "cancellation"}, GOLD, "hinglish")
    assert "wrong_intent" in wrong["tags"]


def _pred_stub():
    return {
        "call_id": "call_1",
        "transcript": TR.model_dump(mode="json"),
        "flags": [],
        "actions": [],
        "entities": {},
    }


def test_judge_sheet_hides_judge_and_agreement_is_computed(tmp_path, monkeypatch):
    monkeypatch.setattr(judge_mod, "ROOT", tmp_path)
    d = tmp_path / "eval" / "results" / "r1"
    d.mkdir(parents=True)
    pred = {
        f"c{i}": {
            "transcript": TR.model_dump(mode="json"),
            "summary": f"sum {i}",
            "judge_all_supported": i % 2 == 0,
        }
        for i in range(6)
    }
    (d / "predictions.json").write_text(json.dumps(pred))
    sheet = judge_mod.make_sheet("r1", n=6)
    text = sheet.read_text()
    assert "judge" not in text.lower().split("\n")[0] and "sum 3" in text
    import csv

    rows = list(csv.DictReader(sheet.open()))
    for r in rows:  # human agrees with the judge on all but one
        r["human_all_claims_supported"] = (
            "yes" if pred[r["call_id"]]["judge_all_supported"] else "no"
        )
    rows[0]["human_all_claims_supported"] = (
        "no" if rows[0]["human_all_claims_supported"] == "yes" else "yes"
    )
    with sheet.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    res = judge_mod.agreement("r1")
    assert res["n_graded"] == 6 and res["agreement"] == pytest.approx(5 / 6)


def test_test_split_needs_final_flag(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run_eval", "x.yaml", "--split", "test", "--yes"])
    with pytest.raises(SystemExit, match="--final"):
        run_eval.main()
