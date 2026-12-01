"""Public-guidance retrieval. No diagnosis and no treatment plan."""

from __future__ import annotations

from kp.agents.registry import APPROVED_HEALTH_ENTRYPOINT, AgentPolicyDeniedError
from kp.agents.runtime import RuntimeTurn
from kp.products.personal.logic import health_evidence


class HealthEvidenceAgent:
    entrypoint = APPROVED_HEALTH_ENTRYPOINT


def run_health(turn: RuntimeTurn) -> dict:
    if {tool.id for tool in turn.manifest.spec.tools} != {"retrieve_health_evidence"}:
        raise AgentPolicyDeniedError(turn.manifest.metadata.id, "disallowed_tool")
    found = health_evidence(turn.message)
    citations = []
    for item in found["citations"]:
        citations.append(
            {
                "doc_id": item["doc_id"],
                "chunk_id": item["chunk_id"],
                "corpus": item["corpus"],
                "classification": item["classification"],
                "snippet": item["snippet"],
                "score": item["score"],
            }
        )
    return {
        "answer": found["answer"],
        "citations": citations,
        "acl_decision": "redirect" if found["status"] != "ok" else "allow",
        "degraded": False,
        "model_uri": "deterministic://health-evidence",
        "tokens_in": 0,
        "tokens_out": 0,
    }
