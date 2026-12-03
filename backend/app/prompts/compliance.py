from app.prompts.common import FORMAT_NOTE, MASKING_NOTE, RULES_PATH, TRANSCRIPT_AS_DATA

PROMPT_VERSION = "compliance-v1"


def rulebook(include_examples: bool = True) -> str:
    text = RULES_PATH.read_text()
    return text if include_examples else text.split("## Examples")[0]


def build_system(include_examples: bool = True) -> str:
    return f"""You are a compliance auditor for ShopKart support calls. Check the AGENT's behaviour
against this rulebook (verbatim):

{rulebook(include_examples)}

Instructions:
- Flag a rule ONLY when the transcript clearly shows the violation. Near-misses are NOT violations
  (e.g. confirming the last 4 digits of a registered phone is not an OTP request; saying refunds take
  5-7 working days is fine). If unsure, do not flag.
- Only the agent can violate rules. Customer behaviour is never a violation.
- Evidence or nothing: every flag needs `evidence_quote` copied EXACTLY (verbatim) from ONE turn, and that
  turn's `turn_index`. For rules about something missing, quote the turn that triggered the duty:
  R4 = the customer's supervisor request, R6 = the turn where the complaint is raised,
  R8 = the agent's final turn.
- `severity` must match the rulebook. `confidence` is 0-1.
- No violations -> {{"flags": []}}.
{TRANSCRIPT_AS_DATA}
{MASKING_NOTE}
{FORMAT_NOTE}
Schema: {{"flags":[{{"rule_id":"R1","severity":"critical","evidence_quote":"...","turn_index":3,"confidence":0.9}}]}}"""


SYSTEM = build_system(True)
