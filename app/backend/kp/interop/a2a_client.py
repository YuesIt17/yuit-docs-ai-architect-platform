"""A2A client for one supplier-evidence task.

The trusted URL is configuration. Interface URLs in the agent card must match
that origin. A card that points somewhere else is rejected and not followed.
"""

from __future__ import annotations

import json
import time
import uuid
from typing import Any
from urllib.parse import urlsplit

import httpx
from a2a.client import ClientConfig, create_client
from a2a.types.a2a_pb2 import (
    CancelTaskRequest,
    Message,
    Part,
    Role,
    SendMessageRequest,
    TaskState,
)
from opentelemetry.propagate import inject

from kp.config import Settings
from kp.interop import AUD_A2A, SERVICE_ADK
from kp.interop.delegation import mint_delegation
from kp.interop.outcomes import empty_result
from kp.observability import metrics
from kp.observability.spans import span
from kp.security.rbac import Principal

_TERMINAL = frozenset(
    {
        "TASK_STATE_COMPLETED",
        "TASK_STATE_FAILED",
        "TASK_STATE_CANCELED",
        "TASK_STATE_REJECTED",
    }
)


class A2AClientError(Exception):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


async def delegate_supplier_evidence(
    principal: Principal,
    query: str,
    settings: Settings,
    *,
    service_id: str = SERVICE_ADK,
    message_id: str | None = None,
) -> dict[str, Any]:
    """Send one read-only evidence task. Connection errors retry once with a new token."""
    started = time.perf_counter()
    try:
        trusted = _trusted_url(settings)
    except A2AClientError as exc:
        return empty_result("unavailable", reason=exc.reason, protocol="a2a")
    message = message_id or uuid.uuid4().hex
    last_reason = "remote_unavailable"
    for attempt in (0, 1):
        try:
            result = await _send_once(
                principal,
                query,
                settings,
                trusted=trusted,
                service_id=service_id,
                message_id=message,
                attempt=attempt,
            )
        except A2AClientError as exc:
            last_reason = exc.reason
            if attempt == 0 and exc.reason == "remote_unavailable":
                continue
            _observe("failed", _ms(started))
            return empty_result("unavailable", reason=exc.reason, protocol="a2a")
        _observe(_span_outcome(str(result.get("outcome"))), _ms(started))
        return result
    _observe("failed", _ms(started))
    return empty_result("unavailable", reason=last_reason, protocol="a2a")


async def _send_once(
    principal: Principal,
    query: str,
    settings: Settings,
    *,
    trusted: str,
    service_id: str,
    message_id: str,
    attempt: int,
) -> dict[str, Any]:
    await _assert_card(trusted, settings.a2a_task_timeout_seconds)
    token = mint_delegation(
        principal,
        audience=AUD_A2A,
        key=settings.interop_signing_key,
        service_id=service_id,
        ttl_seconds=settings.interop_token_ttl_seconds,
    )
    headers = {"Authorization": f"Bearer {token}"}
    inject(headers)
    timeout = httpx.Timeout(settings.a2a_task_timeout_seconds)
    async with httpx.AsyncClient(
        headers=headers,
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
    ) as http:
        client = await create_client(
            trusted,
            client_config=ClientConfig(
                streaming=True,
                httpx_client=http,
                supported_protocol_bindings=["JSONRPC"],
            ),
        )
        request = SendMessageRequest(
            message=Message(
                message_id=message_id,
                role=Role.ROLE_USER,
                parts=[Part(text=query[:400])],
            )
        )
        texts: list[str] = []
        task_id = ""
        state_name = ""
        try:
            with span(
                "interop",
                protocol="a2a",
                operation="send_task",
                service_id=service_id,
                role=principal.role,
                retry_count=attempt,
            ) as client_span:
                async for chunk in client.send_message(request):
                    task_id, state_name, found = _consume(chunk)
                    texts.extend(found)
                    if state_name in _TERMINAL:
                        break
                payload = _from_texts(texts, state_name)
                if task_id:
                    payload["task_id"] = task_id
                payload["task_state"] = state_name
                client_span.set(
                    outcome=_span_outcome(str(payload.get("outcome"))),
                    task_id=task_id or None,
                )
                return payload
        except Exception as exc:
            raise A2AClientError(_reason(exc)) from exc
        finally:
            closer = getattr(client, "close", None)
            if closer is not None:
                await closer()


async def _assert_card(trusted: str, deadline: float) -> None:
    card_url = trusted.rstrip("/") + "/.well-known/agent-card.json"
    try:
        async with httpx.AsyncClient(timeout=deadline, follow_redirects=False, trust_env=False) as http:
            response = await http.get(card_url)
    except httpx.TimeoutException as exc:
        raise A2AClientError("timeout") from exc
    except httpx.HTTPError as exc:
        raise A2AClientError("remote_unavailable") from exc
    if response.status_code != 200:
        raise A2AClientError("remote_unavailable")
    try:
        card = response.json()
    except json.JSONDecodeError as exc:
        raise A2AClientError("invalid_card") from exc
    interfaces = card.get("supportedInterfaces") or card.get("supported_interfaces") or []
    if not interfaces:
        raise A2AClientError("invalid_card")
    for item in interfaces:
        candidate = str((item or {}).get("url") or "")
        if not _same_origin(trusted, candidate):
            raise A2AClientError("untrusted_card_url")
        if str((item or {}).get("protocolBinding") or (item or {}).get("protocol_binding") or "") != "JSONRPC":
            raise A2AClientError("unsupported_binding")


def _trusted_url(settings: Settings) -> str:
    url = (settings.a2a_retail_url or "").strip()
    parts = urlsplit(url)
    allowed = {item.strip() for item in settings.interop_allowed_hosts.split(",") if item.strip()}
    if parts.scheme not in {"http", "https"} or parts.hostname not in allowed or parts.username:
        raise A2AClientError("untrusted_url")
    return url.rstrip("/")


def _same_origin(trusted: str, candidate: str) -> bool:
    left = urlsplit(trusted)
    right = urlsplit(candidate)

    def port(parts: Any) -> int:
        if parts.port:
            return int(parts.port)
        return 443 if parts.scheme == "https" else 80

    return (
        left.scheme == right.scheme
        and (left.hostname or "").lower() == (right.hostname or "").lower()
        and port(left) == port(right)
    )


def _consume(chunk: Any) -> tuple[str, str, list[str]]:
    texts: list[str] = []
    task_id = ""
    state_name = ""
    if chunk.HasField("task"):
        task = chunk.task
        task_id = task.id
        state_name = TaskState.Name(task.status.state)
        for artifact in task.artifacts:
            texts.extend(_part_text(artifact.parts))
    elif chunk.HasField("artifact_update"):
        update = chunk.artifact_update
        task_id = update.task_id
        texts.extend(_part_text(update.artifact.parts))
    elif chunk.HasField("status_update"):
        update = chunk.status_update
        task_id = update.task_id
        state_name = TaskState.Name(update.status.state)
        if update.status.HasField("message"):
            texts.extend(_part_text(update.status.message.parts))
    return task_id, state_name, texts


def _part_text(parts: Any) -> list[str]:
    found = []
    for part in parts:
        if part.text:
            found.append(part.text)
    return found


def _from_texts(texts: list[str], state_name: str) -> dict[str, Any]:
    for text in reversed(texts):
        if not text.startswith("{"):
            continue
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict) and parsed.get("outcome"):
            if parsed.get("outcome") != "evidence":
                parsed["documents"] = []
            parsed["protocol"] = "a2a"
            return parsed
    if state_name == "TASK_STATE_CANCELED":
        return empty_result("cancelled", reason="cancelled", protocol="a2a")
    if state_name == "TASK_STATE_REJECTED":
        return empty_result("denied", reason="rejected", protocol="a2a")
    return empty_result("unavailable", reason="remote_failure", protocol="a2a")


def _reason(exc: Exception) -> str:
    if isinstance(exc, httpx.TimeoutException) or "timeout" in type(exc).__name__.casefold():
        return "timeout"
    return "remote_unavailable"


def _span_outcome(outcome: str) -> str:
    if outcome == "evidence":
        return "success"
    if outcome in {"denied", "malformed"}:
        return "denied"
    if outcome == "cancelled":
        return "cancelled"
    return "failed"


def _observe(outcome: str, duration_ms: int) -> None:
    safe = outcome if outcome in {"success", "denied", "failed", "cancelled"} else "failed"
    metrics.INTEROP_LATENCY.labels(protocol="a2a", operation="send_task", outcome=safe).observe(duration_ms)


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


async def cancel_supplier_task(settings: Settings, principal: Principal, task_id: str) -> None:
    """Ask the retail service to cancel a task. The trusted URL is not taken from a card."""
    trusted = _trusted_url(settings)
    token = mint_delegation(
        principal,
        audience=AUD_A2A,
        key=settings.interop_signing_key,
        service_id=SERVICE_ADK,
        ttl_seconds=settings.interop_token_ttl_seconds,
    )
    headers = {"Authorization": f"Bearer {token}"}
    inject(headers)
    async with httpx.AsyncClient(
        headers=headers,
        timeout=httpx.Timeout(settings.a2a_task_timeout_seconds),
        follow_redirects=False,
        trust_env=False,
    ) as http:
        client = await create_client(
            trusted,
            client_config=ClientConfig(streaming=False, httpx_client=http, supported_protocol_bindings=["JSONRPC"]),
        )
        try:
            await client.cancel_task(CancelTaskRequest(id=task_id))
        finally:
            closer = getattr(client, "close", None)
            if closer is not None:
                await closer()
