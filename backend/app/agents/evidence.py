"""Evidence-quote verifier: a quote must really appear in the cited turn (after whitespace normalising)."""

import logging

from app.datagen.util import quote_in
from app.schemas.transcript import Transcript

log = logging.getLogger("callsense.evidence")


def quote_at(tr: Transcript, turn_index: int, quote: str) -> bool:
    return 0 <= turn_index < len(tr.turns) and quote_in(quote, tr.turns[turn_index].text)


def verify(items: list, tr: Transcript, quote_attr: str = "quote") -> tuple[list, list[dict]]:
    """Split items (with .turn_index and a quote attribute) into (verified, dropped-with-reason)."""
    kept, dropped = [], []
    for it in items:
        q = getattr(it, quote_attr)
        if quote_at(tr, it.turn_index, q):
            kept.append(it)
        else:
            reason = (
                "turn_index out of range"
                if not 0 <= it.turn_index < len(tr.turns)
                else "quote not in cited turn"
            )
            log.warning("dropped unverified evidence: %s (%s)", q, reason)
            dropped.append({"item": it.model_dump(mode="json"), "reason": reason})
    return kept, dropped
