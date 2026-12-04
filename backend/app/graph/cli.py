"""CLI for runs:  make run CALL=call_017 | make pending | make approve RUN=<id> ACTION=<n>|all [REJECT=1]"""

import argparse
import json

from app.graph import runner


def main() -> None:
    ap = argparse.ArgumentParser(prog="graph")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("call_id")
    sub.add_parser("pending")
    a = sub.add_parser("approve")
    a.add_argument("run_id")
    a.add_argument("action", help="action index, or 'all'")
    a.add_argument("--reject", action="store_true")
    a.add_argument("--by", default="cli-reviewer")
    args = ap.parse_args()

    if args.cmd == "run":
        run_id, status = runner.start_run(args.call_id)
        print(f"run {run_id}: {status}")
        for i, act in enumerate(runner.pending_actions(run_id) or []):
            print(f"  [{i}] {act['tool']} {json.dumps(act['args'], ensure_ascii=False)}")
    elif args.cmd == "pending":
        for run in runner.list_runs("awaiting_approval"):
            print(run["run_id"], run["call_id"], run["created_at"])
            for i, act in enumerate(runner.pending_actions(run["run_id"]) or []):
                print(f"  [{i}] {act['tool']} - {act['reason']}")
    else:
        acts = runner.pending_actions(args.run_id)
        if acts is None:
            raise SystemExit("run is not waiting for approval")
        idx = range(len(acts)) if args.action == "all" else [int(args.action)]
        verdict = "reject" if args.reject else "approve"
        decisions = [{"index": i, "decision": verdict, "decided_by": args.by} for i in idx]
        print(f"run {args.run_id}: {runner.resume_run(args.run_id, decisions)}")


if __name__ == "__main__":
    main()
