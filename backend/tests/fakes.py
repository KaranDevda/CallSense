import json
from types import SimpleNamespace
from typing import ClassVar


class FakeClient:
    """Scripted Anthropic-like client. Records every request for assertions."""

    def __init__(self, *replies):
        self.replies = [r if isinstance(r, str) else json.dumps(r) for r in replies]
        self.requests = []
        self.messages = self

    def create(self, **kw):
        self.requests.append(kw)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=self.replies.pop(0))],
            usage=SimpleNamespace(input_tokens=50, output_tokens=10),
        )


class RoutedClient:
    """Fake client that answers by which agent is asking (matched on a phrase in the system prompt).
    Safe with parallel nodes. A reply can be a dict (-> JSON) or a raw str (to simulate bad output)."""

    PHRASES: ClassVar[dict[str, str]] = {
        "triage": "You triage customer-support calls",
        "extractor": "You extract facts",
        "compliance": "compliance auditor",
        "summary": "You summarise a customer-support call",
        "planner": "plan follow-up CRM actions",
        "single": "in ONE pass",
    }

    def __init__(self, **replies):
        self.replies = replies
        self.seen: list[str] = []
        self.messages = self

    def create(self, **kw):
        agent = next(k for k, ph in self.PHRASES.items() if ph in kw["system"])
        self.seen.append(agent)
        r = self.replies[agent]
        text = r if isinstance(r, str) else json.dumps(r)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
            usage=SimpleNamespace(input_tokens=50, output_tokens=10),
        )
