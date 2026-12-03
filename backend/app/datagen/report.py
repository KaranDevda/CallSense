"""Dataset report: counts by intent, language, violation type, split + alignment disagreement rate."""

from collections import Counter

from app.datagen.specs import load_specs
from app.datagen.util import DATA, GOLD, SYNTHETIC, read_json

OUT = DATA.parent / "docs" / "dataset_report.md"


def table(title: str, counter: Counter) -> str:
    rows = "\n".join(f"| {k} | {v} |" for k, v in sorted(counter.items()))
    return f"### {title}\n| value | count |\n|---|---|\n{rows}\n"


def build_report(
    specs, generated_ids: set[str], gold: dict, split: dict | None, align: dict | None
) -> str:
    gen = [s for s in specs if s.scenario_id in generated_ids]
    n = len(gen)
    with_viol = sum(1 for s in gen if s.rules_broken)
    tricky = sum(1 for s in gen if s.tricky)
    parts = [
        "# Dataset report (synthetic data only)\n",
        f"- specs: {len(specs)}; transcripts generated: {n}",
        f"- with >=1 violation: {with_viol} ({with_viol / n:.0%})"
        if n
        else "- with violation: n/a",
        f"- tricky: {tricky} ({tricky / n:.0%})" if n else "- tricky: n/a",
        f"- gold drafts: {len(gold)}; human-verified: {sum(1 for g in gold.values() if g.get('verified'))}",
    ]
    if split:
        parts.append(
            f"- split: dev={len(split['dev'])}, test={len(split['test'])}, test_hash=`{split['test_hash']}`"
        )
    else:
        parts.append("- split: not created yet")
    if align:
        parts.append(
            f"- alignment disagreement rate: {align['rate']:.1%} ({align['with_disagreement']}/{align['checked']})"
        )
    else:
        parts.append("- alignment check: not run yet")
    parts.append("")
    parts.append(table("By intent", Counter(s.intent for s in gen)))
    parts.append(table("By language", Counter(s.language for s in gen)))
    parts.append(table("By violation type", Counter(r for s in gen for r in s.rules_broken)))
    parts.append(table("By tricky type", Counter(s.tricky for s in gen if s.tricky)))
    if split:
        by = {c: s for c in split["dev"] + split["test"] for s in specs if s.scenario_id == c}
        parts.append(table("Dev split by intent", Counter(by[c].intent for c in split["dev"])))
        parts.append(table("Test split by intent", Counter(by[c].intent for c in split["test"])))
    return "\n".join(parts)


def main() -> None:
    specs = load_specs()
    ids = {p.stem for p in SYNTHETIC.glob("call_*.json")}
    gold = {p.stem: read_json(p) for p in GOLD.glob("call_*.json")}
    sp = GOLD / "split.json"
    al = SYNTHETIC / "alignment_summary.json"
    text = build_report(
        specs,
        ids,
        gold,
        read_json(sp) if sp.exists() else None,
        read_json(al) if al.exists() else None,
    )
    OUT.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
