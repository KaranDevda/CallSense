"""Pick 150 gold candidates, then split verified ones 50 dev / 100 test and FREEZE with a hash.

python -m app.datagen.split candidates   # stratified 150 to read -> data/gold/candidates.txt
python -m app.datagen.split split        # needs 150 verified; writes data/gold/split.json
python -m app.datagen.split check        # recompute test hash; fails if test gold changed
"""

import argparse
import hashlib
import json
import random
from collections import defaultdict

from sklearn.model_selection import train_test_split

from app.datagen.util import GOLD, read_json, write_json

SPLIT_FILE = GOLD / "split.json"
CAND_FILE = GOLD / "candidates.txt"


def _all_gold() -> dict[str, dict]:
    return {p.stem: read_json(p) for p in sorted(GOLD.glob("call_*.json"))}


def stratified_pick(gold: dict[str, dict], k: int, seed: int = 42) -> list[str]:
    """Pick k ids spread across intents proportionally (tricky + violating calls included by chance of mix)."""
    rng = random.Random(seed)
    by_intent = defaultdict(list)
    for cid, g in gold.items():
        by_intent[g["intent"]].append(cid)
    total = len(gold)
    picked = []
    for ids in by_intent.values():
        ids.sort()
        rng.shuffle(ids)
        picked += ids[: max(1, round(k * len(ids) / total))]
    rest = sorted(set(gold) - set(picked))
    rng.shuffle(rest)
    picked += rest[: max(0, k - len(picked))]
    return sorted(picked[:k])


def candidates(k: int = 150) -> list[str]:
    if CAND_FILE.exists():
        return CAND_FILE.read_text().split()
    picked = stratified_pick(_all_gold(), k)
    CAND_FILE.write_text("\n".join(picked) + "\n")
    return picked


def test_hash(gold: dict[str, dict], test_ids: list[str]) -> str:
    blob = json.dumps({i: gold[i] for i in sorted(test_ids)}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def make_split(gold: dict[str, dict], total: int = 150, dev: int = 50, seed: int = 42) -> dict:
    verified = sorted(c for c, g in gold.items() if g.get("verified"))
    if len(verified) < total:
        raise SystemExit(f"need {total} verified gold labels, have {len(verified)}")
    ids = stratified_pick({c: gold[c] for c in verified}, total, seed)
    intents = [gold[c]["intent"] for c in ids]
    dev_ids, test_ids = train_test_split(
        ids, train_size=dev, test_size=total - dev, stratify=intents, random_state=seed
    )
    dev_ids, test_ids = sorted(dev_ids), sorted(test_ids)
    return {"dev": dev_ids, "test": test_ids, "test_hash": test_hash(gold, test_ids), "seed": seed}


def check() -> bool:
    s = read_json(SPLIT_FILE)
    return test_hash(_all_gold(), s["test"]) == s["test_hash"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["candidates", "split", "check"])
    a = ap.parse_args()
    if a.cmd == "candidates":
        print(len(candidates()), "candidates ->", CAND_FILE)
    elif a.cmd == "split":
        if SPLIT_FILE.exists():
            raise SystemExit(
                "split.json exists: the test set is FROZEN. Delete it only deliberately."
            )
        s = make_split(_all_gold())
        write_json(SPLIT_FILE, s)
        print(f"dev={len(s['dev'])} test={len(s['test'])} test_hash={s['test_hash']}")
    else:
        ok = check()
        print("test set intact" if ok else "TEST SET CHANGED - hash mismatch")
        raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
