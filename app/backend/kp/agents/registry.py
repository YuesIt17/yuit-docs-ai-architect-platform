"""In-process agent registry: load YAML manifests, register, resolve runtime bindings."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import ValidationError

from kp.agents.manifest import AgentManifest, ResolvedAgent
from kp.config import Settings
from kp.infrastructure.llm import LLMClient
from kp.infrastructure.session_memory import uses_postgres


class AgentRegistryError(Exception):
    """Base registry error."""


class AgentNotFoundError(AgentRegistryError):
    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        super().__init__(f"agent not found: {agent_id}")


class AgentDisabledError(AgentRegistryError):
    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        super().__init__(f"agent disabled: {agent_id}")


class AgentRoleDeniedError(AgentRegistryError):
    def __init__(self, agent_id: str, role: str):
        self.agent_id = agent_id
        self.role = role
        super().__init__(f"role {role!r} cannot invoke agent {agent_id}")


class AgentKillSwitchError(AgentRegistryError):
    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        super().__init__(f"agent kill-switch active: {agent_id}")


class AgentRuntimeUnsupportedError(AgentRegistryError):
    """The manifest runtime is registered but this process cannot execute it."""

    def __init__(self, agent_id: str, runtime: str, *, reason: str | None = None):
        self.agent_id = agent_id
        self.runtime = runtime
        self.reason = reason or runtime
        if self.reason == "unsupported_capability":
            message = f"agent {agent_id!r} runtime={runtime!r} does not support this capability"
        else:
            message = (
                f"agent {agent_id!r} runtime={runtime!r} "
                "is not invokable via this endpoint yet; use its API trigger path"
            )
        super().__init__(message)


class AgentPolicyDeniedError(AgentRegistryError):
    """A declared binding is not approved for execution."""

    def __init__(self, agent_id: str, reason: str):
        self.agent_id = agent_id
        self.reason = reason
        super().__init__(f"agent {agent_id} denied: {reason}")


# Entrypoint strings are compared, never imported. User-supplied module paths are rejected.
APPROVED_LANGGRAPH_ENTRYPOINT = "kp.agent.graph:KnowledgeAgent"
APPROVED_ADK_ENTRYPOINT = "kp.agents.adk.reviewer:EngineeringPolicyReviewer"
APPROVED_SUPPLIER_ENTRYPOINT = "kp.agents.adk.supplier:SupplierPolicyEvidenceReviewer"
# Tools the fixed GraphRAG graph actually executes. Anything else is denied.
APPROVED_LANGGRAPH_TOOLS = frozenset({"graph_retrieve", "vector_retrieve"})
# The only tool the engineering-policy reviewer is allowed to execute.
APPROVED_ADK_TOOLS = frozenset({"lookup_engineering_policy"})
# The only tool the supplier-policy reviewer is allowed to execute.
APPROVED_SUPPLIER_TOOLS = frozenset({"delegate_supplier_evidence"})
APPROVED_ENTERPRISE_ENTRYPOINT = "kp.products.enterprise.agent:EnterpriseEvidenceAgent"
APPROVED_SDLC_ENTRYPOINT = "kp.products.engineering.agent:EngineeringSdlcAgent"
APPROVED_NUTRITION_ENTRYPOINT = "kp.products.personal.nutrition:NutritionAssistant"
APPROVED_FITNESS_ENTRYPOINT = "kp.products.personal.fitness:FitnessPlanner"
APPROVED_HEALTH_ENTRYPOINT = "kp.products.personal.health:HealthEvidenceAgent"
APPROVED_HINT_ENTRYPOINT = "kp.products.onboarding.agent:InventoryHintAgent"
APPROVED_DETERMINISTIC_BINDINGS = {
    APPROVED_ENTERPRISE_ENTRYPOINT: frozenset({"lookup_supplier_product", "compare_policy_versions"}),
    APPROVED_SDLC_ENTRYPOINT: frozenset({"read_synthetic_context", "autoreview_spec"}),
    APPROVED_NUTRITION_ENTRYPOINT: frozenset({"nutrition_totals"}),
    APPROVED_FITNESS_ENTRYPOINT: frozenset({"plan_activity"}),
    APPROVED_HEALTH_ENTRYPOINT: frozenset({"retrieve_health_evidence"}),
    APPROVED_HINT_ENTRYPOINT: frozenset({"hint_stock_status"}),
}
APPROVED_ADK_BINDINGS = {
    APPROVED_ADK_ENTRYPOINT: APPROVED_ADK_TOOLS,
    APPROVED_SUPPLIER_ENTRYPOINT: APPROVED_SUPPLIER_TOOLS,
}
APPROVED_ENTRYPOINTS = frozenset(
    {
        APPROVED_LANGGRAPH_ENTRYPOINT,
        APPROVED_ADK_ENTRYPOINT,
        APPROVED_SUPPLIER_ENTRYPOINT,
        *APPROVED_DETERMINISTIC_BINDINGS,
    }
)
# LiteLLM aliases shipped in the local gateway config and Flagd definitions.
APPROVED_GATEWAY_ALIASES = frozenset({"chat-default", "chat-mock"})


class AgentConflictError(AgentRegistryError):
    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        super().__init__(f"agent already registered: {agent_id}")


class AgentManifestInvalidError(AgentRegistryError):
    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


def default_manifests_dir() -> Path:
    """`<backend>/agents` — next to `kp/`, not inside the package."""
    return Path(__file__).resolve().parents[2] / "agents"


def resolve_manifests_dir(settings: Settings) -> Path:
    raw = (settings.agent_manifests_dir or "").strip()
    return Path(raw) if raw else default_manifests_dir()


class AgentRegistry:
    """Loads declarative Agent manifests and binds them to live settings."""

    def __init__(self) -> None:
        self._agents: dict[str, AgentManifest] = {}
        self._sources: dict[str, Literal["disk", "api"]] = {}

    @classmethod
    def from_settings(cls, settings: Settings) -> AgentRegistry:
        registry = cls()
        registry.load_dir(resolve_manifests_dir(settings))
        return registry

    def load_dir(self, directory: Path) -> int:
        """Load `*.yaml` / `*.yml` from directory. Missing directory is a no-op."""
        if not directory.is_dir():
            return 0
        loaded = 0
        for path in sorted(directory.glob("*.yaml")) + sorted(directory.glob("*.yml")):
            self.load_file(path, source="disk", overwrite=True)
            loaded += 1
        return loaded

    def load_file(
        self,
        path: Path,
        *,
        source: Literal["disk", "api"] = "disk",
        overwrite: bool = True,
    ) -> AgentManifest:
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except OSError as exc:
            raise AgentManifestInvalidError(f"cannot read {path}: {exc}") from exc
        except yaml.YAMLError as exc:
            raise AgentManifestInvalidError(f"invalid YAML in {path}: {exc}") from exc
        if not isinstance(raw, dict):
            raise AgentManifestInvalidError(f"{path} must contain a mapping document")
        try:
            manifest = AgentManifest.model_validate(raw)
        except ValidationError as exc:
            raise AgentManifestInvalidError(f"{path}: {exc}") from exc
        return self.register(manifest, source=source, overwrite=overwrite)

    def register(
        self,
        manifest: AgentManifest,
        *,
        source: Literal["disk", "api"] = "api",
        overwrite: bool = False,
    ) -> AgentManifest:
        agent_id = manifest.metadata.id
        if agent_id in self._agents and not overwrite:
            raise AgentConflictError(agent_id)
        self._agents[agent_id] = manifest
        self._sources[agent_id] = source
        return manifest

    def list(self) -> list[AgentManifest]:
        return [self._agents[key] for key in sorted(self._agents)]

    def get(self, agent_id: str) -> AgentManifest | None:
        return self._agents.get(agent_id)

    def require(self, agent_id: str) -> AgentManifest:
        manifest = self.get(agent_id)
        if manifest is None:
            raise AgentNotFoundError(agent_id)
        return manifest

    def authorize(self, agent_id: str, role: str) -> AgentManifest:
        """Return the manifest if enabled and the role may invoke it."""
        manifest = self.require(agent_id)
        if not manifest.spec.enabled:
            raise AgentDisabledError(agent_id)
        allowed = set(manifest.spec.security.required_roles)
        if role not in allowed:
            raise AgentRoleDeniedError(agent_id, role)
        return manifest

    def admit(self, agent_id: str, role: str, *, model_route: str, gateway: str) -> AgentManifest:
        """Authorize a run and reject bindings this process cannot enforce.

        Network and process sandbox fields stay declarative. LangGraph still
        allows only the fixed GraphRAG entrypoint and its two builtin tools.
        The ADK reviewer allows only its approved entrypoint and read-only
        policy lookup. An unknown runtime does not fall back to LangGraph.
        """
        manifest = self.authorize(agent_id, role)
        runtime = manifest.spec.runtime
        if runtime == "langgraph":
            self._admit_langgraph(agent_id, manifest)
        elif runtime == "adk":
            self._admit_adk(agent_id, manifest)
        elif runtime == "deterministic":
            self._admit_deterministic(agent_id, manifest)
        else:
            raise AgentRuntimeUnsupportedError(agent_id, runtime)
        if gateway == "litellm" and (model_route or "").strip() not in APPROVED_GATEWAY_ALIASES:
            raise AgentPolicyDeniedError(agent_id, "disallowed_model")
        return manifest

    @staticmethod
    def _admit_langgraph(agent_id: str, manifest: AgentManifest) -> None:
        if manifest.spec.entrypoint != APPROVED_LANGGRAPH_ENTRYPOINT:
            raise AgentPolicyDeniedError(agent_id, "unapproved_entrypoint")
        tool_ids = {tool.id for tool in manifest.spec.tools}
        tool_kinds = {tool.kind for tool in manifest.spec.tools}
        if tool_ids != APPROVED_LANGGRAPH_TOOLS or tool_kinds != {"builtin"}:
            raise AgentPolicyDeniedError(agent_id, "disallowed_tool")

    @staticmethod
    def _admit_deterministic(agent_id: str, manifest: AgentManifest) -> None:
        expected = APPROVED_DETERMINISTIC_BINDINGS.get(manifest.spec.entrypoint)
        if expected is None:
            raise AgentPolicyDeniedError(agent_id, "unapproved_entrypoint")
        tool_ids = {tool.id for tool in manifest.spec.tools}
        tool_kinds = {tool.kind for tool in manifest.spec.tools}
        sandbox_ids = set(manifest.spec.sandbox.tool_allowlist)
        if tool_ids != expected or tool_kinds != {"builtin"} or sandbox_ids != expected:
            raise AgentPolicyDeniedError(agent_id, "disallowed_tool")

    @staticmethod
    def _admit_adk(agent_id: str, manifest: AgentManifest) -> None:
        expected = APPROVED_ADK_BINDINGS.get(manifest.spec.entrypoint)
        if expected is None:
            raise AgentPolicyDeniedError(agent_id, "unapproved_entrypoint")
        tool_ids = {tool.id for tool in manifest.spec.tools}
        tool_kinds = {tool.kind for tool in manifest.spec.tools}
        sandbox_ids = set(manifest.spec.sandbox.tool_allowlist)
        if tool_ids != expected or tool_kinds != {"builtin"} or sandbox_ids != expected:
            raise AgentPolicyDeniedError(agent_id, "disallowed_tool")

    def resolve(self, agent_id: str, settings: Settings, llm: LLMClient) -> ResolvedAgent:
        manifest = self.require(agent_id)
        cfg = llm.get_config()
        memory = manifest.spec.memory
        if memory.backend == "settings":
            effective_memory = "postgres" if uses_postgres(settings) else "memory"
        else:
            effective_memory = memory.backend
        api_paths = [
            t.path
            for t in manifest.spec.triggers
            if t.type == "api" and t.enabled and t.path
        ]
        return ResolvedAgent(
            manifest=manifest,
            effective_model_provider=cfg.provider,
            effective_model=cfg.model,
            effective_model_uri=cfg.model_uri,
            effective_prompt_version=settings.prompt_version,
            effective_memory_backend=effective_memory,
            tool_ids=[t.id for t in manifest.spec.tools],
            api_trigger_paths=api_paths,
            source=self._sources.get(agent_id, "disk"),
            extras={
                "runtime": manifest.spec.runtime,
                "entrypoint": manifest.spec.entrypoint,
                "index_version": settings.index_version,
                "policy_version": settings.policy_version,
            },
        )
