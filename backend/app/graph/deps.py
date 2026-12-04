"""Process-wide dependencies for graph nodes. Kept out of the LangGraph config so nothing
unserialisable (like an API client) ever lands in a checkpoint. Tests replace `deps.client`."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Deps:
    client: object | None = None  # None -> real Anthropic client inside llm.py
    cache_dir: str | Path | None = None
    dry_run: bool = False  # eval mode: approvals are recorded, but no CRM write is executed
    # Eval/ablation switches (defaults = the production configuration)
    models: dict[str, str] = field(default_factory=dict)  # agent name -> model id override
    verify_evidence: bool = True
    include_examples: bool = True


deps = Deps()
