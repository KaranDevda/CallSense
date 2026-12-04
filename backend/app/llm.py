"""The ONLY place model calls happen: JSON extraction, Pydantic validation,
one retry with the validation error, disk cache, token/cost/latency logging."""

import hashlib
import json
import logging
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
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

# Per-call usage collector. A node does `with track() as usage:` and every call_llm inside appends
# one dict (tokens, cost, latency, cached). Cached replays report the ORIGINAL call's usage so
# re-scoring an eval run from cache still shows its true cost and latency.
_usage_sink: ContextVar[list | None] = ContextVar("llm_usage_sink", default=None)


@contextmanager
def track() -> Iterator[list[dict]]:
    sink: list[dict] = []
    token = _usage_sink.set(sink)
    try:
        yield sink
    finally:
        _usage_sink.reset(token)


def _record(usage: dict) -> None:
    sink = _usage_sink.get()
    if sink is not None:
        sink.append(usage)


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


class OpenAICompatClient:
    """Minimal client for any OpenAI-compatible chat API (Gemini, Groq, OpenRouter...).

    Uses httpx directly (no extra dependency). Retries 429/5xx with backoff because free tiers
    rate-limit aggressively.
    """

    def __init__(self, base_url: str, api_key: str, max_retries: int = 8):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.max_retries = max_retries

    def chat(self, model, system, messages) -> tuple[str, int, int]:
        import httpx

        body = {
            "model": model,
            "max_tokens": 4096,
            "messages": [{"role": "system", "content": system}, *messages],
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        for attempt in range(self.max_retries):
            try:
                r = httpx.post(
                    f"{self.base_url}/chat/completions", json=body, headers=headers, timeout=120
                )
            except httpx.TransportError:  # DNS / connection drop / timeout: wait and retry
                if attempt < self.max_retries - 1:
                    time.sleep(min(2**attempt * 2, 60))
                    continue
                raise
            if r.status_code in (429, 500, 502, 503) and attempt < self.max_retries - 1:
                time.sleep(min(2**attempt * 2, 60))
                continue
            r.raise_for_status()
            data = r.json()
            usage = data.get("usage") or {}
            return (
                data["choices"][0]["message"]["content"] or "",
                usage.get("prompt_tokens", 0),
                usage.get("completion_tokens", 0),
            )
        raise RuntimeError("unreachable")


def _default_client():
    if settings.llm_provider == "openai_compat":
        return OpenAICompatClient(settings.llm_base_url, settings.llm_api_key)
    import anthropic

    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


def _send(client, model, system, messages) -> tuple[str, int, int]:
    if isinstance(client, OpenAICompatClient):
        return client.chat(model, system, messages)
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
        raw = json.loads(f.read_text())
        if "__result__" in raw:  # new format: result + original usage
            _record({**raw["__usage__"], "cached": True})
            return schema.model_validate(raw["__result__"])
        _record(  # old cache file: no usage was stored
            {
                "model": model,
                "tokens_in": 0,
                "tokens_out": 0,
                "cost_inr": 0.0,
                "latency_s": 0.0,
                "attempts": 0,
                "cached": True,
            }
        )
        return schema.model_validate(raw)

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
    usage = {
        "model": model,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_inr": cost_inr(model, tokens_in, tokens_out),
        "latency_s": latency,
        "attempts": attempt + 1,
    }
    f.write_text(json.dumps({"__result__": result.model_dump(mode="json"), "__usage__": usage}))
    _record({**usage, "cached": False})
    return result
