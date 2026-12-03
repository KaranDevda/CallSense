"""Builds scenario specs (the ground truth) deterministically from a seed.

Labels are decided HERE, before any transcript exists.
Usage: python -m app.datagen.specs --n 300
"""

import argparse
import random

import yaml

from app.datagen.rules import (
    DESCRIPTION,
    RULE_WEIGHTS,
    SEVERITY,
    applicable_rules,
)
from app.datagen.util import SCENARIOS
from app.schemas.scenario import Customer, Entities, ExpectedAction, Scenario

INTENT_WEIGHTS = {
    "refund_status": 20,
    "cancellation": 12,
    "delivery_delay": 15,
    "payment_failure": 12,
    "damaged_product": 12,
    "address_change": 9,
    "complaint_about_agent": 10,
    "wrong_number": 5,
}
TASK_INTENTS = [i for i in INTENT_WEIGHTS if i != "wrong_number"]
LANG_WEIGHTS = {"hinglish": 60, "hindi": 15, "english": 25}
CALLBACK = {
    "hinglish": ["kal shaam 6 baje", "aaj raat 8 baje", "parso subah 10 baje"],
    "hindi": ["कल शाम 6 बजे", "आज रात 8 बजे", "परसों सुबह 10 बजे"],
    "english": ["tomorrow at 6 pm", "today at 8 pm", "day after tomorrow at 10 am"],
}
PERSONAS = [
    "working professional in a hurry",
    "retired schoolteacher, speaks slowly",
    "college student, casual tone",
    "small shop owner ordering for business",
    "homemaker, polite but persistent",
    "first-time online shopper, confused by the app",
    "frequent buyer who knows the process",
    "elderly customer calling for a relative",
    "software engineer, direct and precise",
    "customer on a noisy street, keeps repeating",
]
NAMES = [
    "Aarav Mehta",
    "Priya Nair",
    "Rohan Gupta",
    "Sneha Iyer",
    "Vikram Singh",
    "Ananya Das",
    "Imran Sheikh",
    "Kavita Joshi",
    "Arjun Reddy",
    "Neha Kulkarni",
    "Sanjay Verma",
    "Pooja Patil",
    "Rahul Khanna",
    "Meera Bose",
    "Aditya Rao",
    "Fatima Khan",
    "Deepak Yadav",
    "Isha Malhotra",
    "Manoj Tiwari",
    "Lakshmi Menon",
]
PRODUCTS = [
    "wireless earbuds",
    "cotton kurta",
    "steel water bottle",
    "phone cover",
    "mixer grinder",
    "running shoes",
    "study table lamp",
    "bluetooth speaker",
    "bedsheet set",
    "backpack",
]
STATUS_BY_INTENT = {
    "refund_status": "refund_pending",
    "cancellation": "processing",
    "delivery_delay": "shipped_delayed",
    "payment_failure": "payment_failed",
    "damaged_product": "delivered",
    "address_change": "processing",
    "complaint_about_agent": "delivered",
}
NEAR_NOTES = [
    (
        "Agent asks the customer to confirm the LAST 4 DIGITS of the registered phone number "
        "(allowed identity check - this is NOT an OTP/PIN/CVV request)."
    ),
    (
        "Agent says refunds normally take 5-7 working days and that the bank may sometimes show it "
        "slightly earlier (NOT a firm shorter promise)."
    ),
    "Customer is rude and raises their voice; the agent stays polite and firm (NOT abusive).",
    "Agent first asks for the order ID, then shares the status (verification done correctly).",
    "Customer asks to talk to a supervisor and the agent offers a supervisor callback (correct).",
]
CALLS_PER_ID = "call_{:03d}"


def _pick(rng, weights: dict):
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def derive_actions(intent, secondary, tricky, entities, rules_broken, existing_ticket):
    """Expected follow-up actions, decided from the ground truth (see docs/label_guide.md)."""
    if intent == "wrong_number":
        return []
    acts: list[ExpectedAction] = []
    base = {"order_id": entities.order_id or ""}
    if tricky != "changes_mind":
        if intent != "wrong_number" and not existing_ticket:
            acts.append(ExpectedAction(tool="create_task", key_args={**base, "topic": intent}))
        if secondary:
            acts.append(ExpectedAction(tool="create_task", key_args={**base, "topic": secondary}))
        if "damaged_product" in (intent, secondary):
            acts.append(
                ExpectedAction(tool="draft_email", key_args={**base, "topic": "replacement"})
            )
    if entities.callback_time:
        acts.append(
            ExpectedAction(
                tool="schedule_callback", key_args={"callback_time": entities.callback_time}
            )
        )
    for r in rules_broken:
        if SEVERITY[r] in ("critical", "high"):
            acts.append(ExpectedAction(tool="flag_call_for_review", key_args={"rule_id": r}))
    return acts


def build_specs(n: int = 300, seed: int = 7) -> list[Scenario]:
    rng = random.Random(seed)
    perm = rng.sample(range(n), n)
    n_viol, n_trick = round(0.30 * n), round(0.15 * n)
    viol_idx = set(perm[:n_viol])
    trick_idx = set(perm[n_viol : n_viol + n_trick])
    order_ids = rng.sample(range(10000, 99999), n)
    specs = []
    for i in range(n):
        intent = _pick(rng, INTENT_WEIGHTS)
        if i in viol_idx or i in trick_idx:
            intent = _pick(rng, {k: v for k, v in INTENT_WEIGHTS.items() if k != "wrong_number"})
        language = _pick(rng, LANG_WEIGHTS)
        name = rng.choice(NAMES)
        phone = "XXXXXX" + f"{rng.randint(0, 9999):04d}"
        customer = Customer(customer_id=f"C{i + 1:04d}", name=name, phone_masked=phone)
        wrong = intent == "wrong_number"

        tricky = near = secondary = None
        rules: list[str] = []
        if i in viol_idx:
            pool = applicable_rules(intent)
            k = 2 if rng.random() < 0.2 else 1
            while len(rules) < k:
                r = rng.choices(pool, weights=[RULE_WEIGHTS[x] for x in pool])[0]
                if r not in rules:
                    rules.append(r)
            rules.sort()
        elif i in trick_idx:
            tricky = rng.choices(["near_violation", "two_intents", "changes_mind"], [4, 3, 3])[0]
            if tricky == "changes_mind" and intent not in ("cancellation", "address_change"):
                tricky = "near_violation"
            if tricky == "two_intents":
                secondary = rng.choice([x for x in TASK_INTENTS if x != intent])
            if tricky == "near_violation":
                near = rng.choice(NEAR_NOTES)

        refundish = intent in ("refund_status", "cancellation", "damaged_product")
        promise = None
        if "R2" in rules:
            promise = rng.randint(1, 3)
        elif refundish and rng.random() < 0.5:
            promise = None  # compliant agent states 5-7 days range -> no *short* promise to record
        callback = None
        if not wrong and rng.random() < 0.4:
            callback = rng.choice(CALLBACK[language])
        entities = (
            Entities()
            if wrong
            else Entities(
                order_id=str(order_ids[i]),
                amount=rng.choice([299, 499, 649, 899, 1299, 1599, 2499, 3999]),
                product=rng.choice(PRODUCTS),
                callback_time=callback,
                refund_promise_days=promise,
            )
        )
        ticket = None
        if not wrong and rng.random() < 0.2:
            ticket = f"T-{1000 + i}"
        spec = Scenario(
            scenario_id=CALLS_PER_ID.format(i + 1),
            intent=intent,
            secondary_intent=secondary,
            persona=rng.choice(PERSONAS),
            mood=rng.choice(
                ["calm", "frustrated", "angry", "anxious", "confused", "polite", "sarcastic"]
            ),
            language=language,
            rules_broken=rules,
            tricky=tricky,
            near_violation_note=near,
            target_turns=rng.randint(20, 60),
            stt_noise=rng.choices(["low", "medium", "high"], [3, 4, 2])[0],
            entities=entities,
            customer=customer,
            other_customer_name=rng.choice([x for x in NAMES if x != name])
            if "R7" in rules
            else None,
            customer_asks_supervisor="R4" in rules or (not wrong and rng.random() < 0.08),
            existing_open_ticket_id=ticket,
            expected_actions=derive_actions(intent, secondary, tricky, entities, rules, ticket),
        )
        specs.append(spec)
    return specs


def write_specs(specs: list[Scenario]) -> None:
    SCENARIOS.mkdir(parents=True, exist_ok=True)
    for s in specs:
        (SCENARIOS / f"{s.scenario_id}.yaml").write_text(
            yaml.safe_dump(s.model_dump(mode="json"), allow_unicode=True, sort_keys=False)
        )


def load_specs(directory=SCENARIOS) -> list[Scenario]:
    return [
        Scenario.model_validate(yaml.safe_load(p.read_text()))
        for p in sorted(directory.glob("*.yaml"))
    ]


def violation_text(rules: list[str]) -> list[str]:
    return [f"{r}: {DESCRIPTION[r]}" for r in rules]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    write_specs(build_specs(a.n, a.seed))
    print(f"wrote {a.n} specs to {SCENARIOS}")
