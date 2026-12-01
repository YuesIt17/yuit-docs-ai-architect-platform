"""Fixed entrypoint dispatch. User-supplied import paths are not accepted."""

from __future__ import annotations

from kp.agents.registry import (
    APPROVED_ENTERPRISE_ENTRYPOINT,
    APPROVED_FITNESS_ENTRYPOINT,
    APPROVED_HEALTH_ENTRYPOINT,
    APPROVED_HINT_ENTRYPOINT,
    APPROVED_NUTRITION_ENTRYPOINT,
    APPROVED_SDLC_ENTRYPOINT,
    AgentPolicyDeniedError,
)
from kp.agents.runtime import RuntimeTurn
from kp.products.engineering.agent import run_sdlc
from kp.products.enterprise.agent import run_enterprise
from kp.products.onboarding.agent import run_hint
from kp.products.personal.fitness import run_fitness
from kp.products.personal.health import run_health
from kp.products.personal.nutrition import run_nutrition

_HANDLERS = {
    APPROVED_ENTERPRISE_ENTRYPOINT: run_enterprise,
    APPROVED_SDLC_ENTRYPOINT: run_sdlc,
    APPROVED_NUTRITION_ENTRYPOINT: run_nutrition,
    APPROVED_FITNESS_ENTRYPOINT: run_fitness,
    APPROVED_HEALTH_ENTRYPOINT: run_health,
    APPROVED_HINT_ENTRYPOINT: run_hint,
}


def run_product(turn: RuntimeTurn) -> dict:
    handler = _HANDLERS.get(turn.manifest.spec.entrypoint)
    if handler is None:
        raise AgentPolicyDeniedError(turn.manifest.metadata.id, "unapproved_entrypoint")
    return handler(turn)
