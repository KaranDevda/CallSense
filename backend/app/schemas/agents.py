"""Pydantic output schemas for the four specialist agents."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.scenario import Entities, Intent, RuleId


class Triage(BaseModel):
    call_type: Intent
    language: Literal["hinglish", "hindi", "english", "other"]
    needs_compliance: bool
    needs_actions: bool


class Promise(BaseModel):
    text: str  # what was promised, in your words
    quote: str = Field(min_length=3)  # exact words from the transcript
    turn_index: int = Field(ge=0)


class Extraction(BaseModel):
    intent: Intent
    secondary_intent: Intent | None = None
    entities: Entities
    customer_promises: list[Promise] = Field(default_factory=list)
    agent_promises: list[Promise] = Field(default_factory=list)


class ComplianceFlag(BaseModel):
    rule_id: RuleId
    severity: Literal["critical", "high", "medium", "low"]
    evidence_quote: str = Field(min_length=3)
    turn_index: int = Field(ge=0)
    confidence: float = Field(ge=0, le=1)


class Compliance(BaseModel):
    flags: list[ComplianceFlag] = Field(default_factory=list)


Sentiment = Literal["positive", "neutral", "confused", "anxious", "frustrated", "angry"]


class Summary(BaseModel):
    summary: str = Field(min_length=20)
    sentiment_start: Sentiment
    sentiment_end: Sentiment
    resolution_status: Literal["resolved", "pending", "escalated", "unresolved"]
