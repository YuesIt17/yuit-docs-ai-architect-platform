"""Bounded inventory hint. Same invoke response as every other agent."""

from __future__ import annotations

from kp.agents.registry import APPROVED_HINT_ENTRYPOINT, AgentPolicyDeniedError
from kp.agents.runtime import RuntimeTurn


class InventoryHintAgent:
    entrypoint = APPROVED_HINT_ENTRYPOINT


def run_hint(turn: RuntimeTurn) -> dict:
    if {tool.id for tool in turn.manifest.spec.tools} != {"hint_stock_status"}:
        raise AgentPolicyDeniedError(turn.manifest.metadata.id, "disallowed_tool")
    return {
        "answer": "Synthetic aisle 4 shows 12 units of sku-oat-crunch. This hint does not change stock.",
        "citations": [
            {
                "doc_id": "inventory-hint-fixture",
                "chunk_id": "aisle-4",
                "corpus": "synthetic-inventory",
                "classification": "internal",
                "snippet": "sku-oat-crunch count 12",
                "score": 1.0,
            }
        ],
        "acl_decision": "allow",
        "degraded": False,
        "model_uri": "deterministic://inventory-hint",
        "tokens_in": 0,
        "tokens_out": 0,
    }
