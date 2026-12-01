"""Runtime adapters selected from a registered manifest.

Entrypoint strings are never imported. Each runtime reports only the
capabilities this process implements. Cancel and resume are not among them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from kp.agents.manifest import AgentManifest
from kp.agents.registry import (
    APPROVED_ADK_ENTRYPOINT,
    APPROVED_LANGGRAPH_ENTRYPOINT,
    APPROVED_SUPPLIER_ENTRYPOINT,
    AgentPolicyDeniedError,
    AgentRuntimeUnsupportedError,
)
from kp.infrastructure.llm import LLMClient
from kp.security.rbac import Principal


@dataclass(frozen=True)
class RuntimeCapabilities:
    invoke: bool
    stream: bool
    cancel: bool
    resume: bool


@dataclass
class RuntimeTurn:
    """One admitted chat turn. The adapter does not re-check roles or flags."""

    manifest: AgentManifest
    request_id: str
    session_id: str
    message: str
    principal: Principal
    model_alias: str
    thread_id: str | None
    agent: Any
    llm: LLMClient


class AgentRuntimeAdapter(Protocol):
    runtime: str
    capabilities: RuntimeCapabilities

    async def invoke(self, turn: RuntimeTurn) -> dict[str, Any]:
        """Return the agent state dict ChatService maps to ChatResponse."""


class LangGraphRuntime:
    """Wraps the existing KnowledgeAgent. GraphRAG nodes stay in kp.agent.graph."""

    runtime = "langgraph"
    capabilities = RuntimeCapabilities(invoke=True, stream=True, cancel=False, resume=False)

    async def invoke(self, turn: RuntimeTurn) -> dict[str, Any]:
        if turn.manifest.spec.entrypoint != APPROVED_LANGGRAPH_ENTRYPOINT:
            raise AgentPolicyDeniedError(turn.manifest.metadata.id, "unapproved_entrypoint")
        state = await turn.agent.arun(
            {
                "request_id": turn.request_id,
                "message": turn.message,
                "modality": "chat",
                "role": turn.principal.role,
                "user_id": turn.principal.user_id,
                "errors": [],
                "model_alias": turn.model_alias,
            },
            thread_id=turn.thread_id,
        )
        state["runtime"] = self.runtime
        return state


class AdkRuntime:
    """Read-only engineering-policy reviewer. Sessions stay inside ADK."""

    runtime = "adk"
    capabilities = RuntimeCapabilities(invoke=True, stream=False, cancel=False, resume=False)

    def __init__(self) -> None:
        self._sessions: Any = None

    async def invoke(self, turn: RuntimeTurn) -> dict[str, Any]:
        if turn.manifest.spec.entrypoint == APPROVED_ADK_ENTRYPOINT:
            from kp.agents.adk.reviewer import run_review

            state = await run_review(turn, sessions=self._session_service())
        elif turn.manifest.spec.entrypoint == APPROVED_SUPPLIER_ENTRYPOINT:
            from kp.agents.adk.supplier import run_supplier_review

            state = await run_supplier_review(turn, sessions=self._session_service())
        else:
            raise AgentPolicyDeniedError(turn.manifest.metadata.id, "unapproved_entrypoint")
        state["runtime"] = self.runtime
        return state

    def _session_service(self) -> Any:
        if self._sessions is None:
            from google.adk.sessions import InMemorySessionService

            self._sessions = InMemorySessionService()
        return self._sessions


class DeterministicRuntime:
    """Domain products. The entrypoint is a fixed name, never an import of user input."""

    runtime = "deterministic"
    capabilities = RuntimeCapabilities(invoke=True, stream=False, cancel=False, resume=False)

    async def invoke(self, turn: RuntimeTurn) -> dict[str, Any]:
        from kp.products.dispatch import run_product

        state = run_product(turn)
        state["runtime"] = self.runtime
        return state


_LANGGRAPH = LangGraphRuntime()
_ADK = AdkRuntime()
_DETERMINISTIC = DeterministicRuntime()


def get_runtime(runtime: str) -> AgentRuntimeAdapter:
    if runtime == "langgraph":
        return _LANGGRAPH
    if runtime == "adk":
        return _ADK
    if runtime == "deterministic":
        return _DETERMINISTIC
    raise AgentRuntimeUnsupportedError("unknown", runtime)
