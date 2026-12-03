from typing import Literal

from pydantic import BaseModel, Field, model_validator

RuleId = Literal["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"]
Intent = Literal[
    "refund_status",
    "cancellation",
    "delivery_delay",
    "payment_failure",
    "damaged_product",
    "address_change",
    "complaint_about_agent",
    "wrong_number",
]
Language = Literal["hinglish", "hindi", "english"]
Tool = Literal[
    "create_task",
    "schedule_callback",
    "draft_email",
    "flag_call_for_review",
    "update_ticket_status",
]


class Entities(BaseModel):
    order_id: str | None = None
    amount: int | None = None
    product: str | None = None
    callback_time: str | None = None  # exact phrase the agent promises
    refund_promise_days: int | None = None  # firm number of days promised by agent


class ExpectedAction(BaseModel):
    tool: Tool
    key_args: dict[str, str]


class Customer(BaseModel):
    customer_id: str
    name: str
    phone_masked: str  # fake, already masked: XXXXXX1234


class Scenario(BaseModel):
    """Ground truth written BEFORE the transcript exists."""

    scenario_id: str
    intent: Intent
    secondary_intent: Intent | None = None
    persona: str
    mood: Literal["calm", "frustrated", "angry", "anxious", "confused", "polite", "sarcastic"]
    language: Language
    rules_broken: list[RuleId] = Field(default_factory=list)
    tricky: Literal["near_violation", "two_intents", "changes_mind"] | None = None
    near_violation_note: str | None = None
    target_turns: int = Field(ge=20, le=60)
    stt_noise: Literal["low", "medium", "high"]
    entities: Entities
    customer: Customer
    other_customer_name: str | None = None  # used when R7 is broken
    customer_asks_supervisor: bool = False
    existing_open_ticket_id: str | None = None
    expected_actions: list[ExpectedAction] = Field(default_factory=list)

    @model_validator(mode="after")
    def _checks(self):
        if len(self.rules_broken) > 2 or len(set(self.rules_broken)) != len(self.rules_broken):
            raise ValueError("rules_broken must be 0-2 unique rules")
        if self.intent == "wrong_number" and (self.rules_broken or self.expected_actions):
            raise ValueError("wrong_number calls have no violations or actions")
        if "R7" in self.rules_broken and not self.other_customer_name:
            raise ValueError("R7 needs other_customer_name")
        if self.tricky == "near_violation" and self.rules_broken:
            raise ValueError("near_violation calls must not break rules")
        return self
