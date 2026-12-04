"""E0 baseline: ONE Sonnet call that does extraction + summary + compliance + action planning,
returning the same CallAnalysis shape the multi-agent graph produces. The multi-agent system must beat this."""

from app.agents.base import AgentRun, format_transcript, prepare_transcript
from app.agents.evidence import verify
from app.agents.specialists import RULE_SEVERITY
from app.config import settings
from app.llm import call_llm
from app.prompts import single_prompt as p_single
from app.schemas.analysis import CallAnalysis
from app.schemas.transcript import Transcript


def run_single_prompt(
    tr: Transcript,
    *,
    call_id: str,
    customer_id: str | None,
    client=None,
    cache_dir=None,
    prepared: bool = False,
    model: str | None = None,
    verify_evidence: bool = True,
) -> AgentRun:
    tr = tr if prepared else prepare_transcript(tr)
    model = model or settings.model_sonnet
    message = f"call_id: {call_id}\ncustomer_id: {customer_id}\n{format_transcript(tr)}"
    out = call_llm(
        model,
        p_single.SYSTEM,
        [{"role": "user", "content": message}],
        CallAnalysis,
        client=client,
        cache_dir=cache_dir,
    )
    dropped: list[dict] = []
    if verify_evidence:  # same evidence rule the multi-agent specialists get, so E0 vs E1 is fair
        out.compliance, d1 = verify(out.compliance, tr, quote_attr="evidence_quote")
        out.extraction.customer_promises, d2 = verify(out.extraction.customer_promises, tr)
        out.extraction.agent_promises, d3 = verify(out.extraction.agent_promises, tr)
        dropped = d1 + d2 + d3
    for f in out.compliance:
        f.severity = RULE_SEVERITY[f.rule_id]
    return AgentRun("single_prompt", out, p_single.PROMPT_VERSION, model, dropped)
