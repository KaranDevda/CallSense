from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.scenario import Entities, ExpectedAction, Intent, Language, RuleId


class Turn(BaseModel):
    speaker: Literal["agent", "customer"]
    text: str = Field(min_length=1)
    start: float = Field(ge=0)  # seconds from call start


class Transcript(BaseModel):
    call_id: str
    language: Language
    turns: list[Turn]


class EvidenceQuote(BaseModel):
    rule_id: RuleId
    turn_index: int = Field(ge=0)
    quote: str = Field(min_length=3)


class GeneratedCall(BaseModel):
    """What the generator model must return."""

    turns: list[Turn] = Field(min_length=6, max_length=90)
    violation_evidence: list[EvidenceQuote] = Field(default_factory=list)


class GoldViolation(BaseModel):
    rule_id: RuleId
    evidence_quote: str
    turn_index: int


class Gold(BaseModel):
    call_id: str
    intent: Intent
    secondary_intent: Intent | None = None
    entities: Entities
    violations: list[GoldViolation] = Field(default_factory=list)
    expected_actions: list[ExpectedAction] = Field(default_factory=list)
    tricky: str | None = None
    verified: bool = False  # True only after a human read the full call
    warnings: list[str] = Field(default_factory=list)  # generator/alignment notes to resolve
