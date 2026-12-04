"""LangGraph state for one call (the SOP's CallState). Parallel branches write different keys;
`errors` and `dropped` use an add-reducer so several branches can append in the same step."""

import operator
from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.actions import (
    ApprovalDecision,
    ExecutedAction,
    ProposedAction,
    RejectedAction,
)
from app.schemas.agents import ComplianceFlag, Extraction, Summary, Triage
from app.schemas.transcript import Transcript


class CallState(BaseModel):
    call_id: str
    customer_id: str | None = None
    transcript: Transcript | None = None  # PII-masked canonical transcript, set by ingest
    triage: Triage | None = None
    extraction: Extraction | None = None
    compliance: list[ComplianceFlag] = Field(default_factory=list)
    summary: Summary | None = None
    proposed_actions: list[ProposedAction] = Field(default_factory=list)  # after guardrails
    rejected_by_guardrails: list[RejectedAction] = Field(default_factory=list)
    approvals: list[ApprovalDecision] = Field(default_factory=list)
    executed: list[ExecutedAction] = Field(default_factory=list)
    errors: Annotated[list[str], operator.add] = Field(default_factory=list)
    dropped: Annotated[list[dict], operator.add] = Field(
        default_factory=list
    )  # unverified evidence
