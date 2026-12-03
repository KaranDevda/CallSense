"""The ONLY place model calls happen: JSON extraction, Pydantic validation,
one retry with the validation error, disk cache, token/cost/latency logging."""

import hashlib
import json
import logging
import re
import time
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from app.config import settings

log = logging.getLogger("callsense.llm")

# USD per million tokens (input, output). PLACEHOLDERS - verify against current pricing.
PRICES_USD_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-sonnet-5-5": (3.0, 15.0),
    "claude-haiku-5-5": (1.0, 5.0),
}
USD_TO_INR = 85.0  # rough; adjust


def cost_inr(model: str, tokens_in: int, tokens_out: int) -> float:
    p_in, p_out = PRICES_USD_PER_MTOK.get(model, (0.0, 0.0))
    return (tokens_in * p_in + tokens_out * p_out) / 1_000_000 * USD_TO_INR


def extract_json(text: str) -> Any:
    """Pull a JSON value out of model text (handles ```json fences and chatter)."""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidate = m.group(1) if m else text
    start = min((i for i in (candidate.find("{"), candidate.find("[")) if i != -1), default=-1)
    if start == -1:
        raise ValueError("no JSON found in model output")
    value, _ = json.JSONDecoder().raw_decode(candidate[start:])
    return value


def cache_key(model: str, system: str, messages: list[dict], schema: type[BaseModel]) -> str:
    blob = json.dumps(
        [model, system, messages, schema.model_json_schema()], sort_keys=True, ensure_ascii=False
    )
    return hashlib.sha256(blob.encode()).hexdigest()


def _default_client():
    import anthropic

    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


def _send(client, model, system, messages) -> tuple[str, int, int]:
    resp = client.messages.create(model=model, max_tokens=4096, system=system, messages=messages)
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    return text, resp.usage.input_tokens, resp.usage.output_tokens


def call_llm[T: BaseModel](
    model: str,
    system: str,
    messages: list[dict],
    schema: type[T],
    *,
    client=None,
    cache_dir: str | Path | None = None,
) -> T:
    cache_path = Path(cache_dir or settings.cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    f = cache_path / f"{cache_key(model, system, messages, schema)}.json"
    if f.exists():
        log.info("llm cache hit model=%s", model)
        return schema.model_validate_json(f.read_text())

    client = client or _default_client()
    convo = list(messages)
    tokens_in = tokens_out = 0
    start = time.perf_counter()
    last_err: Exception | None = None
    for attempt in range(2):  # first try + one retry
        text, ti, to = _send(client, model, system, convo)
        tokens_in += ti
        tokens_out += to
        try:
            result = schema.model_validate(extract_json(text))
            break
        except (ValueError, ValidationError) as e:
            last_err = e
            convo = convo + [
                {"role": "assistant", "content": text},
                {
                    "role": "user",
                    "content": f"Your output was invalid: {e}\nReturn ONLY corrected JSON.",
                },
            ]
    else:
        raise ValueError(f"model output failed validation after retry: {last_err}")

    latency = time.perf_counter() - start
    log.info(
        "llm call model=%s tokens_in=%d tokens_out=%d cost_inr=%.4f latency_s=%.2f attempts=%d",
        model,
        tokens_in,
        tokens_out,
        cost_inr(model, tokens_in, tokens_out),
        latency,
        attempt + 1,
    )
    f.write_text(result.model_dump_json())
    return result
