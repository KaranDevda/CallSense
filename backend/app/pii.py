"""Mask OTP digits, phone numbers and card numbers BEFORE any model sees the transcript.

Tokens: [OTP], [PHONE_1], [PHONE_2]..., [CARD]. A masked token still tells the model that a value
was spoken (e.g. an OTP was requested and given) without exposing it. Order IDs and amounts are kept.
"""

import re

from app.schemas.transcript import Transcript, Turn

OTP_CONTEXT = re.compile(r"otp|\bpin\b|cvv|ओटीपी|पिन", re.IGNORECASE)
CARD = re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9](?:[\s-]?\d){9}(?!\d)")
SPACED_DIGITS = re.compile(r"(?<!\d)\d(?:[\s,.-]\d){3,7}(?!\d)")  # "4 4 1 9"
PLAIN_DIGITS = re.compile(r"(?<![\w-])\d{4,8}(?!\w)")
ORDERISH = re.compile(r"(order|id|ticket|number|नंबर|आर्डर)\W{0,12}$", re.IGNORECASE)


def _mask_otp_digits(text: str) -> str:
    text = SPACED_DIGITS.sub("[OTP]", text)

    def plain(m: re.Match) -> str:
        return m.group(0) if ORDERISH.search(text[: m.start()]) else "[OTP]"

    return PLAIN_DIGITS.sub(plain, text)


def mask_text_turns(texts: list[str]) -> list[str]:
    phones: dict[str, str] = {}

    def phone(m: re.Match) -> str:
        digits = re.sub(r"\D", "", m.group(0))[-10:]
        return phones.setdefault(digits, f"[PHONE_{len(phones) + 1}]")

    out, prev_ctx = [], False
    for t in texts:
        ctx = bool(OTP_CONTEXT.search(t))
        t = CARD.sub("[CARD]", t)
        t = PHONE.sub(phone, t)
        if ctx or prev_ctx:  # the reply to an OTP request rarely repeats the word "OTP"
            t = _mask_otp_digits(t)
        prev_ctx = ctx
        out.append(t)
    return out


def mask_transcript(tr: Transcript) -> Transcript:
    masked = mask_text_turns([t.text for t in tr.turns])
    turns = [
        Turn(speaker=t.speaker, text=m, start=t.start)
        for t, m in zip(tr.turns, masked, strict=True)
    ]
    return Transcript(call_id=tr.call_id, language=tr.language, turns=turns)
