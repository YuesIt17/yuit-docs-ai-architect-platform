"""A2A server for the LangGraph supplier-evidence agent.

Protocol subset: A2A 1.0 JSON-RPC via a2a-sdk 1.4. Supported operations are
agent-card discovery, message send, task read, and cancel before a terminal
state. gRPC, REST, push notifications, streaming tokens, and tenant partitions
are not supported. The agent card is discovery metadata and is not authenticated.
The task bearer is.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import threading
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types.a2a_pb2 import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    Part,
    Task,
    TaskState,
    TaskStatus,
)
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from kp.interop import AUD_A2A, SERVICE_LANGGRAPH
from kp.interop.delegation import Delegation, DelegationError, bearer_token, verify_delegation
from kp.interop.http import header_map, health_response, trace_id_from, unauthorized_body
from kp.interop.lookup import lookup_count
from kp.interop.outcomes import empty_result
from kp.interop.retail_graph import run_evidence_graph
from kp.observability.spans import span

_DELEGATION: ContextVar[Delegation | None] = ContextVar("a2a_delegation", default=None)
_MAX_INFLIGHT = 4
_MAX_IDEMPOTENT = 256


def build_card(public_url: str) -> AgentCard:
    return AgentCard(
        name="retail-supplier-evidence",
        description="Read-only supplier-policy evidence. The card is not a credential.",
        version="1.0.0",
        default_input_modes=["text/plain"],
        default_output_modes=["application/json"],
        capabilities=AgentCapabilities(streaming=True),
        supported_interfaces=[
            AgentInterface(
                protocol_binding="JSONRPC",
                url=public_url.rstrip("/") + "/",
                protocol_version="1.0",
            )
        ],
        skills=[
            AgentSkill(
                id="supplier-evidence",
                name="Supplier evidence",
                description="Return ACL-scoped supplier-policy citations.",
                tags=["retail", "read-only"],
            )
        ],
    )


class RetailEvidenceExecutor(AgentExecutor):
    """Runs the LangGraph evidence graph once per message id."""

    def __init__(self) -> None:
        self._results: dict[str, dict[str, Any]] = {}
        self._flags: dict[str, threading.Event] = {}
        self._inflight = 0
        self._lock = threading.Lock()

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task_id = context.task_id or ""
        context_id = context.context_id or task_id
        updater = TaskUpdater(event_queue, task_id, context_id)
        await _open_task(event_queue, task_id, context_id)
        delegation = _DELEGATION.get()
        message_id = ""
        if context.message is not None and context.message.message_id:
            message_id = str(context.message.message_id)
        with span(
            "interop",
            protocol="a2a",
            operation="send_task",
            service_id=SERVICE_LANGGRAPH,
            task_id=task_id,
            role=delegation.role if delegation is not None else None,
        ) as task_span:
            if context.tenant:
                await _publish(updater, empty_result("denied", reason="unsupported_tenant", protocol="a2a"))
                task_span.set(outcome="denied", error_category="unsupported_tenant")
                return
            if delegation is None:
                await _publish(updater, empty_result("denied", reason="missing", protocol="a2a"))
                task_span.set(outcome="denied", error_category="policy_denied")
                return
            cached = self._cached(message_id)
            if cached is not None:
                await _publish(updater, cached)
                task_span.set(outcome=_span_outcome(str(cached.get("outcome"))), retry_count=1)
                return
            if not self._acquire():
                await _publish(updater, empty_result("unavailable", reason="busy", protocol="a2a"))
                task_span.set(outcome="failed", error_category="remote_unavailable")
                return
            flag = threading.Event()
            if task_id:
                self._flags[task_id] = flag
            try:
                await updater.start_work()
                if not await _wait_for_delay(flag):
                    await _publish_cancelled(updater)
                    task_span.set(outcome="cancelled")
                    return
                query = (context.get_user_input() or "")[:500]
                result = await asyncio.to_thread(
                    run_evidence_graph,
                    query=query,
                    principal=delegation.principal(),
                    protocol="a2a",
                )
                if flag.is_set():
                    await _publish_cancelled(updater)
                    task_span.set(outcome="cancelled")
                    return
                self._remember(message_id, result)
                await _publish(updater, result)
                task_span.set(outcome=_span_outcome(str(result.get("outcome"))))
            finally:
                self._release()
                self._flags.pop(task_id, None)

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Best-effort cancel before a terminal state. Not an exactly-once guarantee."""
        task_id = context.task_id or ""
        flag = self._flags.get(task_id)
        if flag is not None:
            flag.set()
        updater = TaskUpdater(event_queue, task_id, context.context_id or task_id)
        try:
            await updater.cancel()
        except RuntimeError:
            return

    def _cached(self, message_id: str) -> dict[str, Any] | None:
        if not message_id:
            return None
        with self._lock:
            found = self._results.get(message_id)
            return dict(found) if found is not None else None

    def _remember(self, message_id: str, result: dict[str, Any]) -> None:
        if not message_id:
            return
        with self._lock:
            if len(self._results) >= _MAX_IDEMPOTENT:
                self._results.pop(next(iter(self._results)))
            self._results[message_id] = dict(result)

    def _acquire(self) -> bool:
        with self._lock:
            if self._inflight >= _MAX_INFLIGHT:
                return False
            self._inflight += 1
            return True

    def _release(self) -> None:
        with self._lock:
            self._inflight = max(0, self._inflight - 1)


def build_app(public_url: str) -> Starlette:
    card = build_card(public_url)
    executor = RetailEvidenceExecutor()
    handler = DefaultRequestHandler(
        agent_executor=executor,
        task_store=InMemoryTaskStore(),
        agent_card=card,
    )
    rpc = Starlette(routes=create_jsonrpc_routes(handler, "/"))
    routes: list[Any] = [
        Route("/health", endpoint=_health, methods=["GET"]),
        Route("/ready", endpoint=_health, methods=["GET"]),
    ]
    if os.environ.get("INTEROP_TEST_HOOKS") == "1":
        routes.append(Route("/internal/lookup-count", endpoint=_lookup_count, methods=["GET"]))
    routes.extend(create_agent_card_routes(card))
    routes.append(Mount("/", app=_AuthGate(rpc)))
    return Starlette(routes=routes)


def _health(_request: Request) -> JSONResponse:
    return health_response(SERVICE_LANGGRAPH)


def _lookup_count(_request: Request) -> JSONResponse:
    return JSONResponse({"lookups": lookup_count()})


class _AuthGate:
    def __init__(self, app: Any):
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        headers = header_map(scope)
        try:
            token = bearer_token(headers.get("authorization"))
            delegation = verify_delegation(token, audience=AUD_A2A, key=_signing_key(), consume=True)
        except DelegationError as exc:
            payload = json.dumps(unauthorized_body(exc.reason)).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(payload)).encode("ascii")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": payload})
            return
        trace_id = trace_id_from(headers)
        token_ctx = _DELEGATION.set(delegation)

        async def send_with_trace(message: dict[str, Any]) -> None:
            if message.get("type") == "http.response.start" and trace_id:
                extra = list(message.get("headers") or [])
                extra.append((b"x-trace-id", trace_id.encode("ascii")))
                message = {**message, "headers": extra}
            await send(message)

        try:
            await self.app(scope, receive, send_with_trace)
        finally:
            _DELEGATION.reset(token_ctx)


async def _open_task(event_queue: EventQueue, task_id: str, context_id: str) -> None:
    """Publish the task before any status event. The SDK rejects the other order."""
    status = TaskStatus(state=TaskState.TASK_STATE_SUBMITTED)
    status.timestamp.FromDatetime(datetime.now(UTC))
    await event_queue.enqueue_event(Task(id=task_id, context_id=context_id, status=status))


def _signing_key() -> str:
    return os.environ.get("INTEROP_SIGNING_KEY", "")


async def _wait_for_delay(flag: threading.Event) -> bool:
    raw = os.environ.get("INTEROP_INJECT_LATENCY_MS", "0")
    try:
        delay_ms = min(int(raw), 30_000)
    except ValueError:
        delay_ms = 0
    if delay_ms <= 0:
        return not flag.is_set()
    remaining = delay_ms / 1000
    while remaining > 0:
        if flag.is_set():
            return False
        step = min(0.05, remaining)
        await asyncio.sleep(step)
        remaining -= step
    return not flag.is_set()


async def _publish(updater: TaskUpdater, result: dict[str, Any]) -> None:
    body = json.dumps(_public_result(result), ensure_ascii=False)
    part = Part(text=body)
    outcome = str(result.get("outcome") or "")
    await updater.add_artifact([part], name="supplier-evidence")
    if outcome == "evidence":
        await updater.complete()
        return
    if outcome in {"denied", "malformed"}:
        await updater.reject()
        return
    if outcome == "cancelled":
        await updater.cancel()
        return
    await updater.failed()


async def _publish_cancelled(updater: TaskUpdater) -> None:
    result = empty_result("cancelled", reason="cancelled", protocol="a2a")
    part = Part(text=json.dumps(result))
    await updater.add_artifact([part], name="supplier-evidence")
    await updater.cancel()


def _public_result(result: dict[str, Any]) -> dict[str, Any]:
    """Drop anything that is not part of the evidence contract."""
    documents = result.get("documents") if result.get("outcome") == "evidence" else []
    return {
        "outcome": result.get("outcome"),
        "reason": result.get("reason"),
        "documents": documents if isinstance(documents, list) else [],
        "withheld": int(result.get("withheld") or 0),
        "severity": result.get("severity") or "none",
        "uncertainty": str(result.get("uncertainty") or "")[:500],
        "untrusted": True,
        "protocol": "a2a",
    }


def _span_outcome(outcome: str) -> str:
    if outcome == "evidence":
        return "success"
    if outcome in {"denied", "malformed"}:
        return "denied"
    if outcome == "cancelled":
        return "cancelled"
    return "failed"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="LangGraph supplier-evidence A2A server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8092)
    parser.add_argument("--public-url", default="")
    args = parser.parse_args(argv)
    key = _signing_key()
    if len(key) < 16 or "canary-token-do-not-log" in key.casefold():
        raise SystemExit("INTEROP_SIGNING_KEY must be set to at least 16 characters")
    public_url = args.public_url or f"http://127.0.0.1:{args.port}"
    import uvicorn

    uvicorn.run(
        build_app(public_url),
        host=args.host,
        port=args.port,
        log_level="warning",
        access_log=False,
    )


if __name__ == "__main__":
    main()
