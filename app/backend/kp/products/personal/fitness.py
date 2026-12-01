"""General activity planner. It does not prescribe rehabilitation."""

from __future__ import annotations

from kp.agents.registry import APPROVED_FITNESS_ENTRYPOINT, AgentPolicyDeniedError
from kp.agents.runtime import RuntimeTurn
from kp.products.personal.logic import activity_plan


class FitnessPlanner:
    entrypoint = APPROVED_FITNESS_ENTRYPOINT


def run_fitness(turn: RuntimeTurn) -> dict:
    if {tool.id for tool in turn.manifest.spec.tools} != {"plan_activity"}:
        raise AgentPolicyDeniedError(turn.manifest.metadata.id, "disallowed_tool")
    profile = {
        "equipment": "none",
        "experience": "beginner",
        "accessibility": "seated" if "seated" in turn.message.casefold() else "standing",
        "recovery": "rest_day" if "rest" in turn.message.casefold() else "normal",
    }
    plan = activity_plan(profile, turn.message)
    return {
        "answer": " ".join(plan["steps"]),
        "citations": [
            {
                "doc_id": "fitness-boundary",
                "chunk_id": "v1",
                "corpus": "wellness",
                "classification": "public",
                "snippet": "General activity only. Not rehabilitation.",
                "score": 1.0,
            }
        ],
        "acl_decision": "redirect" if plan["status"] == "redirect" else "allow",
        "degraded": False,
        "model_uri": "deterministic://fitness",
        "tokens_in": 0,
        "tokens_out": 0,
    }
