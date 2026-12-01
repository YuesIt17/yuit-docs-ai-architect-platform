"""Nutrition assistant. Totals come from the synthetic table, not from a model."""

from __future__ import annotations

from kp.agents.registry import APPROVED_NUTRITION_ENTRYPOINT, AgentPolicyDeniedError
from kp.agents.runtime import RuntimeTurn
from kp.products.personal.logic import run_nutrition_graph, safety_redirect


class NutritionAssistant:
    entrypoint = APPROVED_NUTRITION_ENTRYPOINT


def run_nutrition(turn: RuntimeTurn) -> dict:
    if {tool.id for tool in turn.manifest.spec.tools} != {"nutrition_totals"}:
        raise AgentPolicyDeniedError(turn.manifest.metadata.id, "disallowed_tool")
    redirect = safety_redirect(turn.message)
    if redirect:
        return _state(redirect, "redirect")
    totals = run_nutrition_graph(["oats-40g", "apple-100g", "mystery-bar"], ["peanut"])
    answer = (
        f"Known foods: {', '.join(totals['known']) or 'none'}. "
        f"Energy {totals['kcal']} kcal, protein {totals['protein_g']} g. "
        f"Unknown items stay unknown: {', '.join(totals['unknown']) or 'none'}. "
        "These are table estimates, not a prescribed diet."
    )
    return _state(answer, "allow", doc_id="synthetic-nutrient-table-v1", snippet=totals["source"])


def _state(
    answer: str,
    decision: str,
    doc_id: str = "wellness-boundary",
    snippet: str = "General wellness only.",
) -> dict:
    return {
        "answer": answer,
        "citations": [
            {
                "doc_id": doc_id,
                "chunk_id": "v1",
                "corpus": "wellness",
                "classification": "public",
                "snippet": snippet,
                "score": 1.0,
            }
        ],
        "acl_decision": decision,
        "degraded": False,
        "model_uri": "deterministic://nutrition",
        "tokens_in": 0,
        "tokens_out": 0,
    }
