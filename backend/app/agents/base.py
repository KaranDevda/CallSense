"""Shared agent plumbing. All model calls still go through app.llm.call_llm."""

import logging
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from app.llm import call_llm
from app.pii import mask_transcript
from app.schemas.transcript import Transcript, Turn

log = logging.getLogger("callsense.agents")


@dataclass
class AgentRun:
    agent: str
    output: Any
    prompt_version: str
    model: str
    dropped: list[dict] = field(
        default_factory=list
    )  # unverified evidence, kept for logging/review


def sanitize(text: str) -> str:
    """Stop a transcript from closing/opening our <transcript> tag (prompt injection)."""
    return text.replace("<", "(").replace(">", ")")


def prepare_transcript(tr: Transcript) -> Transcript:
    """Canonical transcript every agent sees AND every evidence check uses: PII-masked + sanitized."""
    masked = mask_transcript(tr)
    turns = [Turn(speaker=t.speaker, text=sanitize(t.text), start=t.start) for t in masked.turns]
    return Transcript(call_id=tr.call_id, language=tr.language, turns=turns)


def format_transcript(tr: Transcript) -> str:
    lines = "\n".join(f"[{i}] {t.speaker}: {t.text}" for i, t in enumerate(tr.turns))
    return f"<transcript>\n{lines}\n</transcript>"


def run_llm[T: BaseModel](
    model: str, system: str, tr: Transcript, schema: type[T], *, client=None, cache_dir=None
) -> T:
    return call_llm(
        model,
        system,
        [{"role": "user", "content": format_transcript(tr)}],
        schema,
        client=client,
        cache_dir=cache_dir,
    )
