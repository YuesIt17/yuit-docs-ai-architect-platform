"""Chat use-case: Input Guard → semantic cache (re-auth) → KnowledgeAgent → audit."""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

from kp.agents.manifest import AgentManifest
from kp.agents.registry import (
    AgentKillSwitchError,
    AgentPolicyDeniedError,
    AgentRuntimeUnsupportedError,
)
from kp.agents.runtime import RuntimeTurn, get_runtime
from kp.application.audit import record_request_audit
from kp.config import Settings
from kp.deps import AppContainer
from kp.domain.schemas import ChatRequest, ChatResponse, Citation
from kp.infrastructure.cache import CacheEntry, document_fingerprint
from kp.infrastructure.feature_flags import FlagEvaluation
from kp.observability import metrics
from kp.observability.spans import current_trace_id, span
from kp.security.guardrails import input_guard, output_guard
from kp.security.rbac import Principal, can_access


class ChatService:
    """Orchestrates RAG chat with optional SSE streaming."""

    def __init__(self, container: AppContainer, settings: Settings):
        self.c = container
        self.settings = settings
        self._turn_attrs: dict[str, Any] = {}

    @staticmethod
    def thread_id(principal: Principal, session_id: str) -> str:
        """Bind a dialog to its owner: reusing an id cannot read another user's or role's history."""
        return f"{principal.role}:{principal.user_id}:{session_id}"

    def _cache_model_uri(self) -> str:
        return self.c.llm.get_config().model_uri

    def _authorize_cached_sources(self, principal: Principal, entry: CacheEntry) -> bool:
        """Re-check ACL on every cited source against live document metadata.

        Returns False (treat as miss) if any source is missing or inaccessible.
        """
        docs = self.c.store.documents
        doc_ids = list(entry.source_doc_ids) or [
            str(c.get("doc_id")) for c in entry.citations if c.get("doc_id")
        ]
        if not doc_ids and entry.citations:
            return False
        for doc_id in doc_ids:
            doc = docs.get(doc_id)
            if doc is None:
                return False
            if not can_access(principal, doc.classification, doc.allowed_roles):
                return False
        # Refresh citation classifications from live metadata
        for cit in entry.citations:
            doc = docs.get(cit.get("doc_id"))
            if doc is None:
                return False
            cit["classification"] = doc.classification
            if not can_access(principal, doc.classification, doc.allowed_roles):
                return False
        return True

    def _changed_sources(self, entry: CacheEntry) -> set[str]:
        """Sources edited since this answer was cached. Deleted ones are handled by the ACL re-check."""
        changed = set()
        for doc_id in entry.source_doc_ids:
            doc = self.c.store.documents.get(doc_id)
            if doc is None:
                continue
            if entry.source_fingerprints.get(doc_id) != document_fingerprint(doc.text):
                changed.add(doc_id)
        return changed

    def _lookup_cache(self, message: str, principal: Principal) -> CacheEntry | None:
        entry = self.c.cache.get(
            message,
            principal.role,
            self.settings.index_version,
            policy_version=self.settings.policy_version,
            prompt_version=self.settings.prompt_version,
            model_uri=self._cache_model_uri(),
        )
        if not entry:
            return None
        changed = self._changed_sources(entry)
        if changed:
            metrics.CACHE_EVICTIONS.inc(self.c.cache.evict_documents(changed))
            self.c.cache.misses += 1
            if self.c.cache.hits > 0:
                self.c.cache.hits -= 1
            return None
        if not self._authorize_cached_sources(principal, entry):
            self.c.cache.misses += 1
            if self.c.cache.hits > 0:
                self.c.cache.hits -= 1
            return None
        # Output guard + PII on cache hit
        classifications = [c.get("classification", "public") for c in entry.citations]
        guarded = output_guard(entry.answer, entry.citations, principal.role, classifications)
        if not guarded.ok:
            return None
        entry.answer = guarded.text
        return entry

    def _maybe_put_cache(
        self,
        message: str,
        principal: Principal,
        state: dict[str, Any],
    ) -> None:
        if state.get("acl_decision") != "allow":
            return
        if state.get("degraded"):
            return
        citations = state.get("citations") or []
        source_ids = [str(c.get("doc_id")) for c in citations if c.get("doc_id")]
        documents = self.c.store.documents
        self.c.cache.put(
            message,
            principal.role,
            CacheEntry(
                answer=state.get("answer", ""),
                citations=citations,
                index_version=self.settings.index_version,
                policy_version=self.settings.policy_version,
                prompt_version=self.settings.prompt_version,
                model_uri=self._cache_model_uri(),
                source_doc_ids=source_ids,
                source_fingerprints={
                    doc_id: document_fingerprint(documents[doc_id].text)
                    for doc_id in source_ids
                    if doc_id in documents
                },
            ),
        )

    def _cache_response(
        self,
        *,
        cached: CacheEntry,
        session_id: str,
        request_id: str,
    ) -> ChatResponse:
        cfg = self.c.llm.get_config()
        return ChatResponse(
            answer=cached.answer,
            citations=[Citation(**x) for x in cached.citations],
            session_id=session_id,
            request_id=request_id,
            acl_decision="allow_cache",
            model_uri="cache://semantic",
            llm_provider=cfg.provider,
            index_version=self.settings.index_version,
        )

    def _attribution(self, agent_id: str, flags: FlagEvaluation) -> dict[str, Any]:
        cfg = self.c.llm.get_config()
        return {
            "agent_id": agent_id,
            "team_id": self.settings.llm_team_id,
            "gateway": cfg.gateway,
            "model_route": flags.model_route,
            "prompt_version": flags.prompt_version,
            "flag_variant": flags.variants,
            "flag_provider": flags.provider_status,
        }

    def _enrich(self, state: dict[str, Any]) -> dict[str, Any]:
        merged = dict(state)
        merged.update(self._turn_attrs)
        return merged

    def require_agent(
        self, body: ChatRequest, principal: Principal
    ) -> tuple[AgentManifest, FlagEvaluation, str]:
        """Authorize via flags + registry. Raises kill-switch / registry errors."""
        agent_id = (body.agent_id or self.settings.default_agent_id).strip()
        flags = self.c.flags.evaluate(
            agent_id=agent_id, role=principal.role, user_id=principal.user_id
        )
        self._turn_attrs = self._attribution(agent_id, flags)
        known = self.c.registry.get(agent_id)
        if known is not None:
            self._turn_attrs["agent_version"] = known.metadata.version
            self._turn_attrs["runtime"] = known.spec.runtime
        if flags.kill_switch or not flags.agent_enabled:
            raise AgentKillSwitchError(agent_id)
        manifest = self.c.registry.admit(
            agent_id,
            principal.role,
            model_route=flags.model_route,
            gateway=self.c.llm.get_config().gateway,
        )
        return manifest, flags, agent_id

    async def _invoke_runtime(
        self,
        manifest: AgentManifest,
        *,
        message: str,
        principal: Principal,
        request_id: str,
        session_id: str,
        model_alias: str,
        thread_id: str | None,
    ) -> dict[str, Any]:
        adapter = get_runtime(manifest.spec.runtime)
        turn = RuntimeTurn(
            manifest=manifest,
            request_id=request_id,
            session_id=session_id,
            message=message,
            principal=principal,
            model_alias=model_alias,
            thread_id=thread_id,
            agent=self.c.agent,
            llm=self.c.llm,
        )
        from kp.observability.agent_attrs import classify_chat_outcome

        with span(
            "agent",
            runtime=adapter.runtime,
            request_id=request_id,
            agent_id=manifest.metadata.id,
            manifest_version=manifest.metadata.version,
            gateway_alias=model_alias or "none",
            mode="live" if self.c.llm.get_config().provider != "MOCK" else "MOCK",
        ) as agent_span:
            state = await adapter.invoke(turn)
            if not state.get("trace_id"):
                state["trace_id"] = current_trace_id()
            outcome, error_category = classify_chat_outcome(state)
            agent_span.set(outcome=outcome, error_category=error_category)
            metrics.AGENT_OUTCOMES.labels(runtime=adapter.runtime, outcome=outcome).inc()
        return state

    def _finish_turn(
        self,
        state: dict[str, Any],
        *,
        message: str,
        principal: Principal,
        request_id: str,
        session_id: str,
        started: float,
        in_dialog: bool,
        flags: FlagEvaluation,
        cache: bool,
    ) -> ChatResponse:
        state = self._enrich(state)
        state["prompt_version"] = flags.prompt_version
        record_request_audit(self.c, self.settings, request_id, principal, state, started, "chat")
        citations = [Citation(**x) for x in state.get("citations") or []]
        if cache and not in_dialog:
            self._maybe_put_cache(message, principal, state)
        metrics.CACHE_HIT_RATE.set(self.c.cache.hit_rate)
        metrics.REQUESTS.labels(endpoint="chat", status=state.get("acl_decision", "allow")).inc()
        cfg = self.c.llm.get_config()
        return ChatResponse(
            answer=state.get("answer", ""),
            citations=citations,
            session_id=session_id,
            request_id=request_id,
            degraded=state.get("degraded", False),
            acl_decision=state.get("acl_decision", "allow"),
            model_uri=state.get("model_uri") or cfg.model_uri,
            llm_provider=cfg.provider,
            index_version=self.settings.index_version,
        )

    def _audit_admission_denial(
        self,
        exc: AgentPolicyDeniedError | AgentRuntimeUnsupportedError,
        *,
        request_id: str,
        principal: Principal,
        started: float,
    ) -> None:
        decision = "deny_policy" if isinstance(exc, AgentPolicyDeniedError) else "deny_runtime"
        reason = exc.reason
        denied = self._enrich(
            {
                "answer": "",
                "citations": [],
                "acl_decision": decision,
                "degraded": False,
                "model_uri": self._cache_model_uri(),
                "tokens_in": 0,
                "tokens_out": 0,
                "policy_reason": reason,
                "trace_id": current_trace_id(),
            }
        )
        record_request_audit(self.c, self.settings, request_id, principal, denied, started, "chat")
        metrics.REQUESTS.labels(endpoint="chat", status=decision).inc()
        metrics.UNAUTHORIZED_BLOCKS.labels(boundary="admission", reason=decision).inc()

    async def handle(self, body: ChatRequest, principal: Principal) -> ChatResponse | Any:
        """Run a chat turn; returns ChatResponse or ("stream", async generator) for SSE."""
        started = time.perf_counter()
        request_id = str(uuid.uuid4())
        session_id = body.session_id or str(uuid.uuid4())
        thread = self.thread_id(principal, body.session_id) if body.session_id else None
        try:
            manifest, flags, agent_id = self.require_agent(body, principal)
        except AgentKillSwitchError:
            denied = self._enrich(
                {
                    "answer": "Agent invocations are temporarily disabled by the emergency kill-switch.",
                    "citations": [],
                    "acl_decision": "deny_kill_switch",
                    "degraded": False,
                    "model_uri": self._cache_model_uri(),
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "trace_id": current_trace_id(),
                }
            )
            # Attribution may be empty if flags never ran; fill agent id at least.
            denied.setdefault("agent_id", (body.agent_id or self.settings.default_agent_id).strip())
            denied.setdefault("team_id", self.settings.llm_team_id)
            denied.setdefault("gateway", self.c.llm.get_config().gateway)
            record_request_audit(self.c, self.settings, request_id, principal, denied, started, "chat")
            metrics.REQUESTS.labels(endpoint="chat", status="kill_switch").inc()
            raise
        except (AgentPolicyDeniedError, AgentRuntimeUnsupportedError) as exc:
            self._audit_admission_denial(
                exc, request_id=request_id, principal=principal, started=started
            )
            raise

        # SEC-01: Input Guard before cache lookup
        guard = input_guard(body.message)
        if not guard.ok:
            metrics.REQUESTS.labels(endpoint="chat", status="guard_deny").inc()
            denied = self._enrich(
                {
                    "answer": "Request rejected by the input guard (suspected prompt injection).",
                    "citations": [],
                    "acl_decision": "deny_input",
                    "degraded": False,
                    "model_uri": self._cache_model_uri(),
                    "tokens_in": 0,
                    "tokens_out": 0,
                }
            )
            record_request_audit(self.c, self.settings, request_id, principal, denied, started, "chat")
            if body.stream:
                return ("stream", self._deny_stream(denied, request_id, session_id))
            return ChatResponse(
                answer=denied["answer"],
                citations=[],
                session_id=session_id,
                request_id=request_id,
                acl_decision="deny_input",
                model_uri=denied["model_uri"],
                llm_provider=self.c.llm.get_config().provider,
                index_version=self.settings.index_version,
            )
        message = guard.text
        adapter = get_runtime(manifest.spec.runtime)
        if body.stream and not adapter.capabilities.stream:
            unsupported = AgentRuntimeUnsupportedError(
                agent_id,
                manifest.spec.runtime,
                reason="unsupported_capability",
            )
            self._audit_admission_denial(
                unsupported, request_id=request_id, principal=principal, started=started
            )
            raise unsupported

        # GraphRAG cache and checkpoints stay on the LangGraph runtime only.
        in_dialog = False
        if adapter.runtime == "langgraph":
            in_dialog = bool(thread and await self.c.agent.session_history(thread))
            cached = None
            if not in_dialog:
                with span("cache", request_id=request_id, role=principal.role, agent_id=agent_id):
                    cached = self._lookup_cache(message, principal)
            if cached:
                if thread:
                    await self.c.agent.record_turn(
                        thread, message, cached.answer, list(cached.source_doc_ids)
                    )
                metrics.CACHE_HIT_RATE.set(self.c.cache.hit_rate)
                metrics.REQUESTS.labels(endpoint="chat", status="cache").inc()
                state = self._enrich(
                    {
                        "answer": cached.answer,
                        "citations": cached.citations,
                        "acl_decision": "allow_cache",
                        "degraded": False,
                        "model_uri": "cache://semantic",
                        "tokens_in": 0,
                        "tokens_out": 0,
                        "trace_id": current_trace_id(),
                    }
                )
                record_request_audit(
                    self.c, self.settings, request_id, principal, state, started, "chat"
                )
                if body.stream:
                    return ("stream", self._cache_stream(cached, request_id, session_id))
                return self._cache_response(cached=cached, session_id=session_id, request_id=request_id)

        if body.stream:
            metrics.REQUESTS.labels(endpoint="chat", status="stream").inc()
            events = self._event_stream(
                manifest,
                message,
                principal,
                request_id,
                session_id,
                started,
                thread,
                in_dialog,
                flags.model_route,
            )
            return ("stream", events)

        state = await self._invoke_runtime(
            manifest,
            message=message,
            principal=principal,
            request_id=request_id,
            session_id=session_id,
            model_alias=flags.model_route,
            thread_id=thread,
        )
        return self._finish_turn(
            state,
            message=message,
            principal=principal,
            request_id=request_id,
            session_id=session_id,
            started=started,
            in_dialog=in_dialog,
            flags=flags,
            cache=adapter.runtime == "langgraph",
        )

    async def _deny_stream(
        self, denied: dict[str, Any], request_id: str, session_id: str
    ) -> AsyncIterator[str]:
        cfg = self.c.llm.get_config()
        yield (
            "event: meta\ndata: "
            + json.dumps(
                {
                    "request_id": request_id,
                    "session_id": session_id,
                    "model_uri": denied.get("model_uri"),
                    "llm_provider": cfg.provider,
                }
            )
            + "\n\n"
        )
        payload = {
            "answer": denied["answer"],
            "citations": [],
            "degraded": False,
            "acl_decision": "deny_input",
            "model_uri": denied.get("model_uri"),
            "llm_provider": cfg.provider,
        }
        yield f"event: final\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

    async def _cache_stream(
        self, cached: CacheEntry, request_id: str, session_id: str
    ) -> AsyncIterator[str]:
        cfg = self.c.llm.get_config()
        yield (
            "event: meta\ndata: "
            + json.dumps(
                {
                    "request_id": request_id,
                    "session_id": session_id,
                    "model_uri": "cache://semantic",
                    "llm_provider": cfg.provider,
                    "cache_hit": True,
                }
            )
            + "\n\n"
        )
        payload = {
            "answer": cached.answer,
            "citations": cached.citations,
            "degraded": False,
            "acl_decision": "allow_cache",
            "model_uri": "cache://semantic",
            "llm_provider": cfg.provider,
        }
        yield f"event: final\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

    async def _event_stream(
        self,
        manifest: AgentManifest,
        message: str,
        principal: Principal,
        request_id: str,
        session_id: str,
        started: float,
        thread: str | None,
        in_dialog: bool,
        model_alias: str,
    ) -> AsyncIterator[str]:
        state = await self._invoke_runtime(
            manifest,
            message=message,
            principal=principal,
            request_id=request_id,
            session_id=session_id,
            model_alias=model_alias,
            thread_id=thread,
        )
        if not in_dialog:
            self._maybe_put_cache(message, principal, state)
        cfg = self.c.llm.get_config()
        yield (
            "event: meta\ndata: "
            + json.dumps(
                {
                    "request_id": request_id,
                    "session_id": session_id,
                    "model_uri": state.get("model_uri") or cfg.model_uri,
                    "llm_provider": cfg.provider,
                }
            )
            + "\n\n"
        )
        payload = {
            "answer": state.get("answer", ""),
            "citations": state.get("citations") or [],
            "degraded": state.get("degraded", False),
            "acl_decision": state.get("acl_decision", "allow"),
            "model_uri": state.get("model_uri") or cfg.model_uri,
            "llm_provider": cfg.provider,
        }
        yield f"event: final\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        if not state.get("trace_id"):
            state["trace_id"] = current_trace_id()
        record_request_audit(
            self.c, self.settings, request_id, principal, self._enrich(state), started, "chat"
        )
