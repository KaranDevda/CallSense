"""Turn each scenario spec into a transcript + a DRAFT gold file (verified=false).

Usage: python -m app.datagen.generate --limit 5      (preview first!)
       python -m app.datagen.generate --all
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from app.config import settings
from app.datagen.rules import DESCRIPTION
from app.datagen.specs import load_specs
from app.datagen.util import GOLD, SYNTHETIC, quote_in, write_json
from app.llm import call_llm
from app.schemas.scenario import Scenario
from app.schemas.transcript import GeneratedCall, Gold, GoldViolation, Transcript

SYSTEM = """You write realistic, entirely fictional customer-support call transcripts for ShopKart, \
a fictional Indian e-commerce company. Follow the scenario spec EXACTLY: it is the ground truth.

Style rules:
- Speakers are "agent" and "customer". Alternate naturally; around the target number of turns.
- Language: hinglish = Hindi+English mixed in Roman script; hindi = Devanagari script; english = Indian English.
- Realistic fillers ("haan ji", "ek minute", "ji sir", "hmm"), interruptions (a turn ending with "--"),
  and speech-to-text errors scaled to stt_noise (e.g. wrong homophones, dropped words, numbers spoken
  as digits with spaces). Never add stage directions.
- Write the order_id as digits and the amount as a number (e.g. "1,299 rupaye") somewhere in the call.
  If callback_time is given, the agent says that exact phrase when promising a callback.
  If refund_promise_days is given, the agent firmly promises the refund in that many days.
- `start` = seconds from call start, increasing, about 4-15 seconds per turn.
- ShopKart refund policy is 5-7 working days. Agents are named Riya, Amit, Pooja or Sameer.
- COMPLIANCE: the agent breaks EXACTLY the rules in rules_broken and NO others. For every other rule
  the agent behaves correctly (never asks OTP/PIN/CVV/card number; verifies identity by registered
  phone or order ID before sharing order details; offers escalation when a supervisor is requested;
  is polite; gives a ticket number like T-1234 for complaints; closes by asking if anything else is needed).
  If near_violation_note is given, the call must contain that almost-violation and it must NOT be a violation.
- Entities and the final customer outcome must match the spec. wrong_number: the caller dialled the wrong
  company/number, the call ends quickly with no actions.
- The transcript is fiction: use fake data only.

Return ONLY JSON: {"turns":[{"speaker":"agent|customer","text":"...","start":0.0}],
"violation_evidence":[{"rule_id":"R1","turn_index":3,"quote":"exact words copied from that turn"}]}
violation_evidence has one entry per rule in rules_broken (empty list if none). `quote` must be copied
verbatim from turns[turn_index].text. For rules about something MISSING quote the triggering turn:
R4 = the customer's supervisor request, R6 = where the complaint is raised, R8 = the agent's final turn."""


def spec_brief(spec: Scenario) -> dict:
    d = spec.model_dump(mode="json", exclude={"expected_actions", "customer"})
    d["customer_name"] = spec.customer.name
    d["rules_broken_described"] = [f"{r}: {DESCRIPTION[r]}" for r in spec.rules_broken]
    return d


def check_generated(spec: Scenario, gen: GeneratedCall) -> tuple[list[GoldViolation], list[str]]:
    """Code-side checks. Returns verified violations + warnings for human review."""
    warnings, violations = [], []
    n = len(gen.turns)
    if not (spec.target_turns * 0.5 <= n <= spec.target_turns * 1.6):
        warnings.append(f"turn count {n} far from target {spec.target_turns}")
    for ev in gen.violation_evidence:
        ok = ev.turn_index < n and quote_in(ev.quote, gen.turns[ev.turn_index].text)
        if not ok:
            warnings.append(f"evidence quote for {ev.rule_id} not found at turn {ev.turn_index}")
            continue
        violations.append(
            GoldViolation(rule_id=ev.rule_id, evidence_quote=ev.quote, turn_index=ev.turn_index)
        )
    got = {v.rule_id for v in violations}
    if got != set(spec.rules_broken):
        warnings.append(f"verified rules {sorted(got)} != spec {sorted(spec.rules_broken)}")
    full = " ".join(t.text for t in gen.turns)
    e = spec.entities
    if e.order_id and e.order_id not in full.replace(" ", ""):
        warnings.append("order_id not found in transcript")
    if e.callback_time and not quote_in(e.callback_time, full):
        warnings.append("callback_time phrase not found verbatim")
    return violations, warnings


def generate_one(spec: Scenario, *, client=None, cache_dir=None, force=False) -> list[str]:
    out = SYNTHETIC / f"{spec.scenario_id}.json"
    if out.exists() and not force:
        return ["skipped (exists)"]
    gen = call_llm(
        settings.model_sonnet,
        SYSTEM,
        [{"role": "user", "content": json.dumps(spec_brief(spec), ensure_ascii=False)}],
        GeneratedCall,
        client=client,
        cache_dir=cache_dir,
    )
    violations, warnings = check_generated(spec, gen)
    write_json(
        out,
        Transcript(call_id=spec.scenario_id, language=spec.language, turns=gen.turns).model_dump(
            mode="json"
        ),
    )
    gold = Gold(
        call_id=spec.scenario_id,
        intent=spec.intent,
        secondary_intent=spec.secondary_intent,
        entities=spec.entities,
        violations=violations,
        expected_actions=spec.expected_actions,
        tricky=spec.tricky,
        warnings=warnings,
    )
    write_json(GOLD / f"{spec.scenario_id}.json", gold.model_dump(mode="json"))
    return warnings


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    specs = load_specs()
    if not a.all:
        # preview: spread across intents/languages instead of the first N
        specs = specs[: a.limit]

    def safe(s):
        # One failed call (e.g. provider 503) must not kill the whole batch; re-run to fill gaps.
        try:
            return generate_one(s, force=a.force)
        except Exception as e:  # noqa: BLE001 - keep the batch alive
            return f"FAILED {type(e).__name__}: {e}"

    with ThreadPoolExecutor(a.workers) as ex:
        results = list(ex.map(safe, specs))
    for s, w in zip(specs, results, strict=True):
        print(s.scenario_id, "OK" if not w else (w if isinstance(w, str) else f"WARN {w}"))
    failed = sum(isinstance(w, str) for w in results)
    if failed:
        print(f"{failed} failed; re-run the same command to retry only those")


if __name__ == "__main__":
    main()
