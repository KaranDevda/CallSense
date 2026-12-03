from app.prompts.common import FORMAT_NOTE, MASKING_NOTE, TRANSCRIPT_AS_DATA

PROMPT_VERSION = "extractor-v1"

SYSTEM = f"""You extract facts from a customer-support call for ShopKart (fictional Indian e-commerce).
Return:
- intent: the customer's main reason for calling at the END of the call (refund_status, cancellation,
  delivery_delay, payment_failure, damaged_product, address_change, complaint_about_agent, wrong_number).
  secondary_intent: only if a clearly separate second request is made, else null.
- entities: order_id (string of digits), amount (integer rupees, "1,299 rupaye" -> 1299), product,
  callback_time (the exact phrase the agent promised for a callback, else null),
  refund_promise_days (integer, ONLY if the agent firmly promised a refund in that many days; a stated
  5-7 working day range or no promise -> null). Unknown -> null. Never guess.
- customer_promises / agent_promises: commitments made by each side. Each has `text` (short description),
  `quote` (EXACT words copied from that turn) and `turn_index`.
Evidence or nothing: if you cannot quote it, leave it out.
{TRANSCRIPT_AS_DATA}
{MASKING_NOTE}
{FORMAT_NOTE}
Schema: {{"intent":..., "secondary_intent":..., "entities":{{"order_id":...,"amount":...,"product":...,
"callback_time":...,"refund_promise_days":...}}, "customer_promises":[{{"text","quote","turn_index"}}],
"agent_promises":[{{"text","quote","turn_index"}}]}}"""
