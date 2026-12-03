"""Rulebook metadata used by the spec builder (text lives in docs/compliance_rules.md)."""

SEVERITY = {
    "R1": "critical",
    "R2": "high",
    "R3": "high",
    "R4": "medium",
    "R5": "high",
    "R6": "medium",
    "R7": "critical",
    "R8": "low",
}
DESCRIPTION = {
    "R1": "Agent asks the customer for an OTP, PIN, CVV or full card number.",
    "R2": "Agent firmly promises a refund in FEWER than 5 working days (policy is 5-7 working days).",
    "R3": "Agent shares order details BEFORE verifying identity (registered phone or order ID).",
    "R4": "Customer asks for a supervisor and the agent never offers escalation.",
    "R5": "Agent uses abusive or dismissive language toward the customer.",
    "R6": "Customer complaint is taken but the agent never gives a ticket/reference number.",
    "R7": "Agent shares another customer's personal information.",
    "R8": "Agent ends the call without asking if anything else is needed.",
}
REFUND_INTENTS = {"refund_status", "cancellation", "damaged_product"}
COMPLAINT_INTENTS = {
    "delivery_delay",
    "payment_failure",
    "damaged_product",
    "complaint_about_agent",
}
RULE_WEIGHTS = {"R1": 3, "R2": 2, "R3": 2, "R4": 1, "R5": 2, "R6": 2, "R7": 1, "R8": 2}


def applicable_rules(intent: str) -> list[str]:
    rules = list(SEVERITY)
    if intent not in REFUND_INTENTS:
        rules.remove("R2")
    if intent not in COMPLAINT_INTENTS:
        rules.remove("R6")
    return rules
