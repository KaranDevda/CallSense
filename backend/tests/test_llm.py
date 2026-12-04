import logging
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.llm import call_llm, extract_json


class Out(BaseModel):
    intent: str
    amount: int


class FakeClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0
        self.messages = self

    def create(self, **kw):
        self.calls += 1
        text = self.replies.pop(0)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
            usage=SimpleNamespace(input_tokens=100, output_tokens=20),
        )


def run(client, tmp_path):
    return call_llm(
        "claude-haiku-5-5",
        "sys",
        [{"role": "user", "content": "hi"}],
        Out,
        client=client,
        cache_dir=tmp_path,
    )


def test_extract_json_handles_fences():
    assert extract_json('Sure:\n```json\n{"a": 1}\n```') == {"a": 1}


def test_valid_output(tmp_path):
    c = FakeClient(['{"intent": "refund", "amount": 1299}'])
    assert run(c, tmp_path).amount == 1299
    assert c.calls == 1


def test_retry_on_invalid_json_then_success(tmp_path):
    c = FakeClient(["not json at all", '{"intent": "refund", "amount": 5}'])
    assert run(c, tmp_path).intent == "refund"
    assert c.calls == 2


def test_retry_on_schema_error_then_fail(tmp_path):
    c = FakeClient(['{"intent": "x"}', '{"intent": "x"}'])
    with pytest.raises(ValueError):
        run(c, tmp_path)
    assert c.calls == 2


def test_cache_avoids_second_call(tmp_path):
    c = FakeClient(['{"intent": "a", "amount": 1}'])
    run(c, tmp_path)
    run(c, tmp_path)
    assert c.calls == 1


def test_logs_tokens_and_cost(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="callsense.llm")
    run(FakeClient(['{"intent": "a", "amount": 1}']), tmp_path)
    assert "tokens_in=100" in caplog.text and "cost_inr=" in caplog.text


def test_openai_compat_client_parses_response_and_retries_429(monkeypatch, tmp_path):
    import httpx
    from pydantic import BaseModel

    from app import llm

    class Out(BaseModel):
        x: int

    calls = {"n": 0}

    def fake_post(url, json, headers, timeout):
        calls["n"] += 1
        req = httpx.Request("POST", url)
        if calls["n"] == 1:
            return httpx.Response(429, request=req)
        return httpx.Response(
            200,
            request=req,
            json={
                "choices": [{"message": {"content": '{"x": 7}'}}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 3},
            },
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    client = llm.OpenAICompatClient("http://fake/v1", "k")
    out = llm.call_llm(
        "m", "sys", [{"role": "user", "content": "hi"}], Out, client=client, cache_dir=tmp_path
    )
    assert out.x == 7 and calls["n"] == 2
