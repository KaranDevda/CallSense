"""Action planner: reads the specialists' outputs + CRM context, proposes tool calls (not yet trusted)."""

import json
from datetime import datetime

from app.agents.base import AgentRun, format_transcript
from app.config import settings
from app.llm import call_llm
from app.prompts import planner as p_planner
from app.schemas.actions import PlannerOutput
from app.schemas.state import CallState
from mcp_server import tools_read
from mcp_server.core import IST


def read_context(customer_id: str | None) -> dict:
    """Read-only CRM context via the MCP read tools (the same functions the MCP server exposes)."""
    if not customer_id:
        return {"customer": None, "open_tasks": [], "past_calls": []}
    cust = tools_read.get_customer(customer_id=customer_id)
    tasks = tools_read.get_open_tasks(customer_id=customer_id)
    past = tools_read.search_past_calls(customer_id=customer_id, limit=3)
    return {
        "customer": cust.get("result"),
        "open_tasks": (tasks.get("result") or {}).get("tasks", []),
        "past_calls": (past.get("result") or {}).get("calls", []),
        "read_tools": ["get_customer", "get_open_tasks", "search_past_calls"],
    }


def build_message(state: CallState, ctx: dict, today: str) -> str:
    specialists = {
        "triage": state.triage.model_dump(mode="json") if state.triage else "FAILED/SKIPPED",
        "extraction": state.extraction.model_dump(mode="json") if state.extraction else "FAILED",
        "compliance_flags": [f.model_dump(mode="json") for f in state.compliance],
        "summary": state.summary.model_dump(mode="json") if state.summary else "FAILED",
    }
    return (
        f"Today is {today} (India time).\ncall_id: {state.call_id}\n"
        f"customer_id: {state.customer_id}\n"
        f"CRM context:\n{json.dumps(ctx, ensure_ascii=False, default=str)}\n"
        f"Specialist outputs:\n{json.dumps(specialists, ensure_ascii=False)}\n"
        f"{format_transcript(state.transcript)}"
    )


def run_planner(
    state: CallState, ctx: dict, *, client=None, cache_dir=None, model: str | None = None
) -> AgentRun:
    model = model or settings.model_sonnet
    today = datetime.now(IST).date().isoformat()
    out = call_llm(
        model,
        p_planner.SYSTEM,
        [{"role": "user", "content": build_message(state, ctx, today)}],
        PlannerOutput,
        client=client,
        cache_dir=cache_dir,
    )
    return AgentRun("planner", out, p_planner.PROMPT_VERSION, model)
