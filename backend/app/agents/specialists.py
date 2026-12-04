"""The four specialist agents. Each: prepared transcript in, validated Pydantic out."""

from app.agents.base import AgentRun, prepare_transcript, run_llm
from app.agents.evidence import verify
from app.config import settings
from app.prompts import compliance as p_compliance
from app.prompts import extractor as p_extractor
from app.prompts import summary as p_summary
from app.prompts import triage as p_triage
from app.schemas.agents import Compliance, Extraction, Summary, Triage
from app.schemas.transcript import Transcript

RULE_SEVERITY = {
    "R1": "critical",
    "R2": "high",
    "R3": "high",
    "R4": "medium",
    "R5": "high",
    "R6": "medium",
    "R7": "critical",
    "R8": "low",
}


def run_triage(
    tr: Transcript, *, client=None, cache_dir=None, prepared: bool = False, model: str | None = None
) -> AgentRun:
    tr = tr if prepared else prepare_transcript(tr)
    model = model or settings.model_haiku
    out = run_llm(model, p_triage.SYSTEM, tr, Triage, client=client, cache_dir=cache_dir)
    return AgentRun("triage", out, p_triage.PROMPT_VERSION, model)


def run_extractor(
    tr: Transcript, *, client=None, cache_dir=None, prepared: bool = False, model: str | None = None
) -> AgentRun:
    tr = tr if prepared else prepare_transcript(tr)
    model = model or settings.model_sonnet
    out = run_llm(
        model,
        p_extractor.SYSTEM,
        tr,
        Extraction,
        client=client,
        cache_dir=cache_dir,
    )
    out.customer_promises, d1 = verify(out.customer_promises, tr)
    out.agent_promises, d2 = verify(out.agent_promises, tr)
    return AgentRun("extractor", out, p_extractor.PROMPT_VERSION, model, d1 + d2)


def run_compliance(
    tr: Transcript,
    *,
    client=None,
    cache_dir=None,
    prepared: bool = False,
    include_examples: bool = True,
    verify_evidence: bool = True,
    model: str | None = None,
) -> AgentRun:
    """verify_evidence=False and include_examples=False exist for the Phase 6 ablations (E3, E4)."""
    tr = tr if prepared else prepare_transcript(tr)
    model = model or settings.model_sonnet
    out = run_llm(
        model,
        p_compliance.build_system(include_examples),
        tr,
        Compliance,
        client=client,
        cache_dir=cache_dir,
    )
    dropped: list[dict] = []
    if verify_evidence and settings.enable_evidence_verification:
        out.flags, dropped = verify(out.flags, tr, quote_attr="evidence_quote")
    for f in out.flags:  # severity comes from the rulebook, not from the model
        f.severity = RULE_SEVERITY[f.rule_id]
    return AgentRun("compliance", out, p_compliance.PROMPT_VERSION, model, dropped)


def run_summary(
    tr: Transcript, *, client=None, cache_dir=None, prepared: bool = False, model: str | None = None
) -> AgentRun:
    tr = tr if prepared else prepare_transcript(tr)
    model = model or settings.model_haiku
    out = run_llm(model, p_summary.SYSTEM, tr, Summary, client=client, cache_dir=cache_dir)
    return AgentRun("summary", out, p_summary.PROMPT_VERSION, model)


AGENTS = {
    "triage": run_triage,
    "extractor": run_extractor,
    "compliance": run_compliance,
    "summary": run_summary,
}
