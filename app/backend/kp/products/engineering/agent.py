"""Chat entry for the synthetic SDLC reviewer."""

from __future__ import annotations

from kp.agents.registry import APPROVED_SDLC_ENTRYPOINT, AgentPolicyDeniedError
from kp.agents.runtime import RuntimeTurn
from kp.products.engineering.workspace import EngineeringWorkspace


class EngineeringSdlcAgent:
    entrypoint = APPROVED_SDLC_ENTRYPOINT


def run_sdlc(turn: RuntimeTurn) -> dict:
    declared = {tool.id for tool in turn.manifest.spec.tools}
    if declared != {"read_synthetic_context", "autoreview_spec"}:
        raise AgentPolicyDeniedError(turn.manifest.metadata.id, "disallowed_tool")
    from kp.deps import get_container

    draft = EngineeringWorkspace(get_container().run_service).draft_spec(turn.principal)
    review = draft["review"]
    answer = (
        f"Specification {draft['spec_hash']} "
        f"{'passed' if review['passed'] else 'failed'} AutoReview. "
        "Patch execution is NOT_IMPLEMENTED."
    )
    return {
        "answer": answer,
        "citations": [
            {
                "doc_id": "ISSUE-14",
                "chunk_id": "ISSUE-14.md",
                "corpus": "synthetic-repo",
                "classification": "internal",
                "snippet": draft["spec"]["title"],
                "score": 1.0,
            }
        ],
        "acl_decision": "allow",
        "degraded": False,
        "model_uri": "deterministic://engineering-sdlc",
        "tokens_in": 0,
        "tokens_out": 0,
    }
