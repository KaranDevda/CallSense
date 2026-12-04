"""Print the experiment tables (markdown) from eval/results/*/summary.json. Numbers come ONLY from there.

python eval/compare_runs.py e0_single_prompt_test e1_multi_agent_sonnet_test ...
python eval/compare_runs.py --by-language e0_single_prompt_test e2_multi_agent_haiku_mix_test
"""

import argparse
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"


def load(run: str) -> dict:
    p = RESULTS / run / "summary.json"
    if not p.exists():
        raise SystemExit(f"no results for '{run}' ({p})")
    return json.loads(p.read_text())


def f(v, kind: str = "f3") -> str:
    if v is None:
        return "n/a"
    return {
        "f3": f"{v:.3f}",
        "inr": f"Rs {v:.2f}",
        "s": f"{v:.1f}s",
        "pct": f"{v:.1%}",
    }[kind]


MAIN_COLS = [
    ("Entity F1", "entity_f1", "f3"),
    ("Compl. recall (critical)", "critical_recall", "f3"),
    ("Compl. precision", "compliance_precision", "f3"),
    ("Action F1", "action_f1", "f3"),
    ("Cost / call", "cost_inr_per_call", "inr"),
    ("p50 latency", "latency_p50_s", "s"),
]


def table(rows: list[tuple[str, dict]], cols=MAIN_COLS) -> str:
    head = "| Run | " + " | ".join(c[0] for c in cols) + " |\n"
    head += "|---|" + "---|" * len(cols) + "\n"
    return head + "".join(
        f"| {name} | " + " | ".join(f(m.get(k), kind) for _, k, kind in cols) + " |\n"
        for name, m in rows
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--by-language", action="store_true")
    a = ap.parse_args()
    runs = {r: load(r) for r in a.runs}
    print("## Overall\n")
    print(table([(r, s["overall"]) for r, s in runs.items()]))
    print("## Other metrics\n")
    other = [
        ("Intent acc.", "intent_accuracy", "f3"),
        ("Intent macro-F1", "intent_macro_f1", "f3"),
        ("Evidence validity", "evidence_validity", "pct"),
        ("Summary faithfulness", "summary_faithfulness", "pct"),
        ("Summary coverage", "summary_coverage", "pct"),
        ("Schema-valid", "schema_valid_rate", "pct"),
        ("p95 latency", "latency_p95_s", "s"),
    ]
    print(table([(r, s["overall"]) for r, s in runs.items()], other))
    print("## Tricky subset\n")
    print(table([(r, s["tricky_subset"]) for r, s in runs.items()]))
    if a.by_language:
        for lang in sorted({lang for s in runs.values() for lang in s["by_language"]}):
            print(f"## Language: {lang}\n")
            print(table([(r, s["by_language"].get(lang, {})) for r, s in runs.items()]))
    print("## Error tags (count of calls)\n")
    tags = sorted({t for s in runs.values() for t in s["error_tag_counts"]})
    print("| Run | " + " | ".join(tags) + " |\n|---|" + "---|" * len(tags))
    for r, s in runs.items():
        print(f"| {r} | " + " | ".join(str(s["error_tag_counts"].get(t, 0)) for t in tags) + " |")


if __name__ == "__main__":
    main()
