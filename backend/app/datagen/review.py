"""Human review helpers. YOU read each call fully, then confirm.

python -m app.datagen.review queue            # list the calls to read
python -m app.datagen.review show call_017    # transcript + draft gold
python -m app.datagen.review confirm call_017 # mark verified (edit the gold JSON first if wrong)
python -m app.datagen.review loop             # walk the todo queue: show, then YOU press a key per call
"""

import argparse
from datetime import UTC, datetime

from app.datagen.util import GOLD, SYNTHETIC, read_json, write_json
from app.schemas.transcript import Gold


def show(call_id: str) -> None:
    tr = read_json(SYNTHETIC / f"{call_id}.json")
    for i, t in enumerate(tr["turns"]):
        print(f"[{i:02d}] {t['start']:6.1f}s {t['speaker']:8s} {t['text']}")
    print("\n--- DRAFT GOLD ---")
    print(Gold.model_validate(read_json(GOLD / f"{call_id}.json")).model_dump_json(indent=2))


def confirm(call_id: str, ack_warnings: bool = False) -> None:
    path = GOLD / f"{call_id}.json"
    gold = Gold.model_validate(read_json(path))  # also validates your manual edits
    if gold.warnings and not ack_warnings:
        raise SystemExit(
            f"{call_id} has warnings {gold.warnings}; fix the gold then pass --ack-warnings"
        )
    data = gold.model_dump(mode="json")
    data["verified"] = True
    data["warnings"] = []
    data["verified_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    write_json(path, data)
    print(f"{call_id} verified")


def loop(ask=input) -> None:
    """Walk the todo queue. Nothing is confirmed unless you answer y/a for that call."""
    from app.datagen.split import candidates

    todo = [c for c in candidates() if not read_json(GOLD / f"{c}.json").get("verified")]
    for n, cid in enumerate(todo, 1):
        show(cid)
        warns = Gold.model_validate(read_json(GOLD / f"{cid}.json")).warnings
        if warns:
            print(f"\n!! WARNINGS: {warns}")
        ans = ask(
            f"\n[{n}/{len(todo)}] {cid}: y=confirm  a=confirm+ack warnings  s=skip  q=quit > "
        )
        ans = ans.strip().lower()
        if ans == "q":
            return
        if ans in ("y", "a"):
            try:
                confirm(cid, ack_warnings=(ans == "a"))
            except SystemExit as e:
                print(e)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["queue", "show", "confirm", "loop"])
    ap.add_argument("call_id", nargs="?")
    ap.add_argument("--ack-warnings", action="store_true")
    a = ap.parse_args()
    if a.cmd == "queue":
        from app.datagen.split import candidates

        for c in candidates():
            g = read_json(GOLD / f"{c}.json")
            print(c, "VERIFIED" if g.get("verified") else "todo")
    elif a.cmd == "loop":
        loop()
    elif a.cmd == "show":
        show(a.call_id)
    else:
        confirm(a.call_id, a.ack_warnings)


if __name__ == "__main__":
    main()
