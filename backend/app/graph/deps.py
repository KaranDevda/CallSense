"""Process-wide dependencies for graph nodes. Kept out of the LangGraph config so nothing
unserialisable (like an API client) ever lands in a checkpoint. Tests replace `deps.client`."""

from dataclasses import dataclass
from pathlib import Path


@dataclass
class Deps:
    client: object | None = None  # None -> real Anthropic client inside llm.py
    cache_dir: str | Path | None = None
    dry_run: bool = False  # eval mode: approvals are recorded, but no CRM write is executed


deps = Deps()
