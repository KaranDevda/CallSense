"""Guardrails: plain code, no model. Every proposed action must pass ALL of these or it is
rejected with a stored reason. (Why code and not a prompt: a prompt can be talked out of a rule.)"""

import re

from pydantic import ValidationError

from app.agents.evidence import quote_at
from app.schemas.actions import ARG_MODELS, ProposedAction, RejectedAction
from app.schemas.transcript import Transcript

MAX_ACTIONS = 5


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def validate_args(tool: str, args: dict) -> dict:
    """Validate and normalise args for a tool (JSON-safe dict). Raises ValueError/ValidationError."""
    model = ARG_MODELS.get(tool)
    if model is None:
        raise ValueError(f"tool '{tool}' is not on the allowlist")
    return model.model_validate(args).model_dump(mode="json")


def check_actions(
    actions: list[ProposedAction],
    tr: Transcript,
    *,
    call_id: str,
    customer_id: str | None,
    open_tasks: list[dict],
    open_tickets: list[dict],
) -> tuple[list[ProposedAction], list[RejectedAction]]:
    accepted: list[ProposedAction] = []
    rejected: list[RejectedAction] = []
    seen: set[tuple] = set()
    task_titles = {_norm(t["title"]) for t in open_tasks}
    ticket_orders = {t["order_id"] for t in open_tickets if t.get("order_id")}
    ticket_ids = {t["ticket_id"] for t in open_tickets}

    def reject(a: ProposedAction, code: str, reason: str) -> None:
        rejected.append(RejectedAction(action=a, code=code, reason=reason))

    for a in actions:
        if a.tool not in ARG_MODELS:
            reject(a, "tool_not_allowed", f"'{a.tool}' is not an allowed tool")
            continue
        try:
            args = validate_args(a.tool, a.args)
        except (ValueError, ValidationError) as e:
            reject(a, "invalid_args", str(e).splitlines()[0][:200])
            continue
        if not a.evidence_quote.strip():
            reject(a, "evidence_missing", "action has no evidence quote")
            continue
        if not quote_at(tr, a.turn_index, a.evidence_quote):
            reject(a, "evidence_not_found", "evidence quote is not in the cited turn")
            continue
        if "customer_id" in args and args["customer_id"] != customer_id:
            reject(a, "customer_mismatch", f"customer_id {args['customer_id']} is not this call's")
            continue
        if "call_id" in args and args["call_id"] != call_id:
            reject(a, "call_mismatch", f"call_id {args['call_id']} is not this call")
            continue
        if a.tool == "update_ticket_status" and args["ticket_id"] not in ticket_ids:
            reject(
                a, "unknown_ticket", f"{args['ticket_id']} is not an open ticket of this customer"
            )
            continue
        if a.tool == "create_task":
            title = _norm(args["title"])
            if title in task_titles:
                reject(a, "duplicate_open_task", "an open task with this title already exists")
                continue
            hit = next((o for o in ticket_orders if o in args["title"]), None)
            if hit:
                reject(
                    a,
                    "duplicate_open_ticket",
                    f"customer already has an open ticket for order {hit}",
                )
                continue
        key = (a.tool, tuple(sorted((k, str(v)) for k, v in args.items())))
        if key in seen:
            reject(a, "duplicate_in_batch", "identical action already proposed")
            continue
        if len(accepted) >= MAX_ACTIONS:
            reject(a, "over_limit", f"more than {MAX_ACTIONS} actions for one call")
            continue
        seen.add(key)
        accepted.append(a.model_copy(update={"args": args}))
    return accepted, rejected
