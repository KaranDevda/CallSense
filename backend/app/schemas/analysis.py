"""One analysis shape shared by the multi-agent graph and the single-prompt baseline,
so the eval harness can score both with the same code."""

from pydantic import BaseModel, Field

from app.schemas.actions import ProposedAction
from app.schemas.agents import ComplianceFlag, Extraction, Summary


class CallAnalysis(BaseModel):
    extraction: Extraction
    summary: Summary
    compliance: list[ComplianceFlag] = Field(default_factory=list)
    proposed_actions: list[ProposedAction] = Field(default_factory=list)
