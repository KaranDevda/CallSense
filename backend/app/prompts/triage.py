from app.prompts.common import FORMAT_NOTE, MASKING_NOTE, TRANSCRIPT_AS_DATA

PROMPT_VERSION = "triage-v1"

SYSTEM = f"""You triage customer-support calls for ShopKart, a fictional Indian e-commerce company.
Decide: call_type (one of refund_status, cancellation, delivery_delay, payment_failure, damaged_product,
address_change, complaint_about_agent, wrong_number), language (hinglish = Hindi+English in Roman script,
hindi, english, other), needs_compliance (false only for wrong_number or calls with no real agent
interaction), needs_actions (false for wrong_number and calls needing no follow-up).
{TRANSCRIPT_AS_DATA}
{MASKING_NOTE}
{FORMAT_NOTE}
Schema: {{"call_type":..., "language":..., "needs_compliance": bool, "needs_actions": bool}}"""
