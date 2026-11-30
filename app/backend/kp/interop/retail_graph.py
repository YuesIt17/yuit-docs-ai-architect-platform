"""LangGraph evidence workflow for synthetic supplier policy.

This is the retail evidence graph the A2A service runs. It reuses role clearance.
It is not the Neo4j GraphRAG chat graph, and it does not replace `graphrag-chat`.
"""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from kp.interop.lookup import execute_lookup, search_supplier_bounded
from kp.security.rbac import Principal


class EvidenceState(TypedDict, total=False):
    query: str
    role: str
    user_id: str
    protocol: str
    result: dict[str, Any]


def _retrieve(state: EvidenceState) -> EvidenceState:
    principal = Principal(user_id=str(state.get("user_id") or ""), role=str(state.get("role") or ""))
    protocol = str(state.get("protocol") or "local")
    result = execute_lookup(
        principal,
        {"query": str(state.get("query") or ""), "limit": 3},
        search_supplier_bounded,
        protocol=protocol,
    )
    return {**state, "result": result}


def build_evidence_graph():
    """Compile the fixed retrieve graph. There is no planner and no write node."""
    graph = StateGraph(EvidenceState)
    graph.add_node("retrieve", _retrieve)
    graph.set_entry_point("retrieve")
    graph.add_edge("retrieve", END)
    return graph.compile()


_GRAPH = None


def run_evidence_graph(*, query: str, principal: Principal, protocol: str = "local") -> dict[str, Any]:
    """Run one retrieval. The compiled graph is process-local and has no checkpointer."""
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_evidence_graph()
    state = _GRAPH.invoke(
        {
            "query": query,
            "role": principal.role,
            "user_id": principal.user_id,
            "protocol": protocol,
        }
    )
    result = state.get("result")
    if not isinstance(result, dict):
        return {
            "outcome": "unavailable",
            "reason": "graph",
            "documents": [],
            "withheld": 0,
            "severity": "none",
            "uncertainty": "The evidence graph did not return a result. This is not a pass.",
            "untrusted": True,
            "protocol": protocol,
        }
    return result
