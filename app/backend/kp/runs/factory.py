"""Wire the run ledger without importing the API container."""

from __future__ import annotations

from kp.agents.registry import AgentRegistry
from kp.config import Settings
from kp.infrastructure.feature_flags import FeatureFlagService
from kp.runs.memory import InMemoryRunStore
from kp.runs.service import RunService


def build_run_store(settings: Settings):
    """Return the process store. Postgres connects on first use."""
    if settings.agent_runs_backend == "memory":
        return InMemoryRunStore()
    if settings.agent_runs_backend == "postgres":
        from kp.infrastructure.session_memory import current_dsn
        from kp.runs.postgres import PostgresRunStore

        return PostgresRunStore(current_dsn(settings))
    raise ValueError("AGENT_RUNS_BACKEND must be memory or postgres")


def build_run_service(
    settings: Settings,
    registry: AgentRegistry,
    flags: FeatureFlagService,
) -> RunService:
    return RunService(build_run_store(settings), registry, flags, settings)
