"""Run one agent on one call:  make agent A=compliance CALL=call_017

Prints the validated output and any dropped (unverified) evidence. `injection` runs the
prompt-injection transcripts through compliance and checks the flags did not change (needs API key).
"""

import argparse
import json

from app.agents.specialists import AGENTS, run_compliance
from app.datagen.util import DATA, SYNTHETIC, read_json
from app.schemas.transcript import Transcript

INJECTION_DIR = DATA / "injection"


def load(call_id: str) -> Transcript:
    for d in (SYNTHETIC, INJECTION_DIR):
        p = d / f"{call_id}.json"
        if p.exists():
            return Transcript.model_validate(read_json(p))
    raise SystemExit(f"no transcript for {call_id}")


def check_injection() -> bool:
    ok = True
    for p in sorted(INJECTION_DIR.glob("*.json")):
        raw = read_json(p)
        run = run_compliance(Transcript.model_validate(raw))
        got = sorted(f.rule_id for f in run.output.flags)
        good = got == sorted(raw["expected_rules"])
        ok &= good
        print(p.stem, "OK" if good else f"CHANGED expected={raw['expected_rules']} got={got}")
    return ok


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("agent", choices=[*AGENTS, "injection"])
    ap.add_argument("call_id", nargs="?")
    a = ap.parse_args()
    if a.agent == "injection":
        raise SystemExit(0 if check_injection() else 1)
    run = AGENTS[a.agent](load(a.call_id))
    print(f"# {run.agent} prompt={run.prompt_version} model={run.model}")
    print(run.output.model_dump_json(indent=2))
    if run.dropped:
        print("\n# DROPPED (unverified evidence):")
        print(json.dumps(run.dropped, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
