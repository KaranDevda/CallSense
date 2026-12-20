import json
import sqlite3
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.datagen import generate, split
from app.datagen.align import AlignmentOut, Found, compare
from app.datagen.report import build_report
from app.datagen.seed_crm import build_sql
from app.datagen.specs import build_specs, load_specs
from app.schemas.scenario import Scenario
from app.schemas.transcript import GeneratedCall

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


@pytest.fixture(scope="module")
def specs():
    return build_specs(300, seed=7)


def test_specs_are_deterministic_and_valid(specs):
    assert [s.model_dump() for s in specs] == [s.model_dump() for s in build_specs(300, seed=7)]
    assert len({s.scenario_id for s in specs}) == 300
    assert len({s.entities.order_id for s in specs if s.entities.order_id}) == sum(
        1 for s in specs if s.entities.order_id
    )


def test_mix_matches_sop(specs):
    assert sum(1 for s in specs if s.rules_broken) == 90  # 30%
    assert sum(1 for s in specs if s.tricky) == 45  # 15%
    assert {s.intent for s in specs} == set(Counter(s.intent for s in specs))
    assert len({s.intent for s in specs}) == 8
    assert {s.language for s in specs} == {"hinglish", "hindi", "english"}
    assert all(len(s.rules_broken) <= 2 for s in specs)


def test_labels_follow_rules(specs):
    for s in specs:
        if s.intent == "wrong_number":
            assert not s.expected_actions and not s.rules_broken
        if "R1" in s.rules_broken or "R7" in s.rules_broken:
            assert any(a.tool == "flag_call_for_review" for a in s.expected_actions)
        if "R2" in s.rules_broken:
            assert s.entities.refund_promise_days in (1, 2, 3)
        if s.existing_open_ticket_id and s.tricky != "two_intents":
            assert not any(a.key_args.get("topic") == s.intent for a in s.expected_actions)


def test_committed_specs_load_and_match_builder(specs):
    on_disk = load_specs()
    assert len(on_disk) == 300
    assert on_disk[10].model_dump() == specs[10].model_dump()


def test_r7_requires_other_customer():
    s = build_specs(10)[0].model_dump()
    s.update(rules_broken=["R7"], other_customer_name=None, intent="refund_status", tricky=None)
    with pytest.raises(ValueError):
        Scenario.model_validate(s)


# ---- generator ----
def _spec_with(rules):
    return next(s for s in build_specs(300) if s.rules_broken == rules and s.entities.order_id)


def _gen(spec, quote, idx=1):
    turns = [
        {
            "speaker": "agent" if i % 2 == 0 else "customer",
            "text": f"turn {i} {spec.entities.order_id} {spec.entities.callback_time or ''}"
            + (f" {quote}" if i == idx else ""),
            "start": i * 5.0,
        }
        for i in range(spec.target_turns)
    ]
    ev = [{"rule_id": r, "turn_index": idx, "quote": quote} for r in spec.rules_broken]
    return GeneratedCall.model_validate({"turns": turns, "violation_evidence": ev})


def test_check_generated_keeps_real_quote_drops_fabricated():
    spec = _spec_with(["R1"])
    ok, w = generate.check_generated(spec, _gen(spec, "aapka OTP bata dijiye"))
    assert [v.rule_id for v in ok] == ["R1"] and not [x for x in w if "evidence" in x]
    bad = _gen(spec, "aapka OTP bata dijiye")
    bad.violation_evidence[0].quote = "never said this sentence"
    ok, w = generate.check_generated(spec, bad)
    assert ok == [] and any("not found" in x for x in w)


def test_generate_one_writes_transcript_and_draft_gold(tmp_path, monkeypatch):
    monkeypatch.setattr(generate, "SYNTHETIC", tmp_path / "syn")
    monkeypatch.setattr(generate, "GOLD", tmp_path / "gold")
    spec = _spec_with(["R1"])
    payload = _gen(spec, "aapka OTP bata dijiye").model_dump_json()

    class Fake:
        messages = SimpleNamespace(
            create=lambda **kw: SimpleNamespace(
                content=[SimpleNamespace(type="text", text=payload)],
                usage=SimpleNamespace(input_tokens=1, output_tokens=1),
            )
        )

    assert generate.generate_one(spec, client=Fake(), cache_dir=tmp_path / "c") == []
    gold = json.loads((tmp_path / "gold" / f"{spec.scenario_id}.json").read_text())
    assert gold["verified"] is False and gold["violations"][0]["rule_id"] == "R1"
    assert generate.generate_one(spec, client=Fake(), cache_dir=tmp_path / "c") == [
        "skipped (exists)"
    ]


# ---- alignment ----
def test_alignment_flags_disagreements():
    spec = _spec_with(["R1"])
    e = spec.entities
    good = AlignmentOut(
        intent=spec.intent,
        violations=[Found(rule_id="R1", quote="otp")],
        order_id=e.order_id,
        amount=e.amount,
        callback_time=e.callback_time,
        refund_promise_days=e.refund_promise_days,
    )
    assert compare(spec, good, "give me your otp") == []
    bad = good.model_copy(update={"violations": [], "order_id": "00000"})
    fields = {r["field"] for r in compare(spec, bad, "x")}
    assert {"violation", "order_id"} <= fields


# ---- CRM seed ----
def test_seed_sql_loads_and_matches_specs(specs):
    db = sqlite3.connect(":memory:")
    db.executescript((MIGRATIONS / "002_crm_base.sql").read_text())
    db.executescript(build_sql(specs))
    n_orders = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    assert n_orders == sum(1 for s in specs if s.entities.order_id)
    open_t = db.execute("SELECT COUNT(*) FROM tickets WHERE status='open'").fetchone()[0]
    assert open_t == sum(1 for s in specs if s.existing_open_ticket_id) > 0
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


# ---- split ----
def _gold(n=40, verified=True):
    intents = ["refund_status", "cancellation", "delivery_delay", "wrong_number"]
    return {
        f"call_{i:03d}": {
            "call_id": f"call_{i:03d}",
            "intent": intents[i % 4],
            "verified": verified,
        }
        for i in range(n)
    }


def test_split_sizes_disjoint_and_hash_detects_change():
    g = _gold(40)
    s = split.make_split(g, total=30, dev=10)
    assert len(s["dev"]) == 10 and len(s["test"]) == 20 and not set(s["dev"]) & set(s["test"])
    assert s == split.make_split(g, total=30, dev=10)  # deterministic
    g[s["test"][0]]["intent"] = (
        "cancellation" if g[s["test"][0]]["intent"] != "cancellation" else "refund_status"
    )
    assert split.test_hash(g, s["test"]) != s["test_hash"]


def test_split_refuses_unverified():
    with pytest.raises(SystemExit):
        split.make_split(_gold(40, verified=False), total=30, dev=10)


def test_report_counts(specs):
    ids = {s.scenario_id for s in specs[:100]}
    text = build_report(
        specs, ids, {}, None, {"rate": 0.05, "with_disagreement": 5, "checked": 100}
    )
    assert "transcripts generated: 100" in text and "5.0%" in text


def test_review_loop_only_confirms_on_explicit_answer(tmp_path, monkeypatch):
    import json

    from app.datagen import review

    gold = tmp_path / "gold"
    syn = tmp_path / "syn"
    gold.mkdir()
    syn.mkdir()
    base = {
        "call_id": "",
        "intent": "wrong_number",
        "entities": {},
        "violations": [],
        "expected_actions": [],
        "verified": False,
        "warnings": [],
    }
    for cid in ("call_901", "call_902"):
        (gold / f"{cid}.json").write_text(json.dumps({**base, "call_id": cid}))
        (syn / f"{cid}.json").write_text(json.dumps({"turns": []}))
    monkeypatch.setattr(review, "GOLD", gold)
    monkeypatch.setattr(review, "SYNTHETIC", syn)
    monkeypatch.setattr("app.datagen.split.candidates", lambda: ["call_901", "call_902"])
    answers = iter(["y", "s"])
    review.loop(ask=lambda _: next(answers))
    assert json.loads((gold / "call_901.json").read_text())["verified"] is True
    assert json.loads((gold / "call_902.json").read_text())["verified"] is False
