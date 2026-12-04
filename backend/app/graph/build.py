"""The LangGraph pipeline:

ingest -> triage -> (extractor | compliance | summary in parallel, per triage) -> planner
       -> guardrails -> await_approval (interrupt) -> execute -> store
"""

from langgraph.graph import END, START, StateGraph

from app.graph import nodes
from app.schemas.state import CallState


def route_after_triage(state: CallState) -> list[str]:
    targets = ["extractor", "summary"]
    if state.triage is None or state.triage.needs_compliance:  # triage failed -> do everything
        targets.append("compliance")
    return targets


def build_graph(checkpointer):
    g = StateGraph(CallState)
    for name, fn in [
        ("ingest", nodes.ingest_node),
        ("triage", nodes.triage_node),
        ("extractor", nodes.extractor_node),
        ("compliance", nodes.compliance_node),
        ("summary", nodes.summary_node),
        ("planner", nodes.planner_node),
        ("guardrails", nodes.guardrails_node),
        ("await_approval", nodes.await_approval_node),
        ("execute", nodes.execute_node),
        ("store", nodes.store_node),
    ]:
        g.add_node(name, fn)
    g.add_edge(START, "ingest")
    g.add_edge("ingest", "triage")
    g.add_conditional_edges("triage", route_after_triage, ["extractor", "compliance", "summary"])
    for specialist in ("extractor", "compliance", "summary"):
        g.add_edge(specialist, "planner")  # all branches finish in one step, so planner runs once
    g.add_edge("planner", "guardrails")
    g.add_edge("guardrails", "await_approval")
    g.add_edge("await_approval", "execute")
    g.add_edge("execute", "store")
    g.add_edge("store", END)
    return g.compile(checkpointer=checkpointer)
