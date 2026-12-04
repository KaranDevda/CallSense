"""Tool arguments and the action lifecycle: proposed -> guardrails -> decision -> executed.
`tool` on a proposal is a plain str on purpose: an unknown tool must reach the guardrail
(and be recorded as rejected) instead of crashing validation."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.scenario import RuleId

Severity = Literal["critical", "high", "medium", "low"]


class CreateTaskArgs(BaseModel):
    customer_id: str
    title: str = Field(min_length=3)
    due_at: datetime
    priority: Literal["low", "normal", "high"]


class ScheduleCallbackArgs(BaseModel):
    customer_id: str
    when: datetime
    reason: str = Field(min_length=3)


class DraftEmailArgs(BaseModel):
    customer_id: str
    subject: str = Field(min_length=3)
    body: str = Field(min_length=10)


class FlagCallArgs(BaseModel):
    call_id: str
    rule_id: RuleId
    severity: Severity


class UpdateTicketArgs(BaseModel):
    ticket_id: str
    status: Literal["open", "in_progress", "resolved", "closed"]
    note: str = Field(min_length=3)


# The allowlist IS this dict: a tool that is not a key here can never be proposed-and-approved.
ARG_MODELS: dict[str, type[BaseModel]] = {
    "create_task": CreateTaskArgs,
    "schedule_callback": ScheduleCallbackArgs,
    "draft_email": DraftEmailArgs,
    "flag_call_for_review": FlagCallArgs,
    "update_ticket_status": UpdateTicketArgs,
}


class ProposedAction(BaseModel):
    tool: str
    args: dict
    reason: str
    evidence_quote: str  # exact words from the cited turn
    turn_index: int = Field(ge=0)


class PlannerOutput(BaseModel):
    actions: list[ProposedAction] = Field(default_factory=list)


class RejectedAction(BaseModel):
    action: ProposedAction
    code: str  # tool_not_allowed | invalid_args | customer_mismatch | evidence_not_found | ...
    reason: str


class ReviewerDecision(BaseModel):
    """What the reviewer sends back when the run is resumed."""

    index: int = Field(ge=0)  # position in the pending (post-guardrail) action list
    decision: Literal["approve", "edit", "reject"]
    args: dict | None = None  # required for "edit"
    note: str = ""
    decided_by: str = "reviewer"


class ApprovalDecision(BaseModel):
    index: int
    tool: str
    decision: Literal["approve", "edit", "reject"]
    approval_id: int  # row in the approvals table, written BEFORE any write tool runs
    decided_by: str
    note: str = ""
    final_args: dict | None = None  # args after the reviewer's edits (None when rejected)


class ExecutedAction(BaseModel):
    index: int
    tool: str
    approval_id: int
    ok: bool
    result: dict | None = None
    error: dict | None = None
    dry_run: bool = False
