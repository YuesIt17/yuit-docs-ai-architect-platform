"""MCP client used by the engineering-policy reviewer when the remote route is on.

One session performs discovery and a single tools/call. The bearer is minted from
the already authenticated principal. The model only supplies the query.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import json
import time
from typing import Any
from urllib.parse import urlsplit

import httpx2
from opentelemetry.propagate import inject

from kp.config import Settings
from kp.interop import AUD_MCP, SERVICE_API
from kp.interop.delegation import mint_delegation
from kp.interop.outcomes import MAX_LIMIT, empty_result
from kp.observability import metrics
from kp.observability.spans import span
from kp.security.rbac import Principal

_ALLOWED_TOOLS = frozenset({"lookup_knowledge"})


class McpClientError(Exception):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def lookup_via_mcp(principal: Principal, query: str, settings: Settings) -> dict[str, Any]:
    """Call the MCP server from a sync tool. A failure does not fall back to local search."""
    try:
        return _run(lookup_via_mcp_async(principal, query, settings), settings.mcp_tool_timeout_seconds + 1)
    except McpClientError as exc:
        return empty_result("unavailable", reason=exc.reason, protocol="mcp")
    except TimeoutError:
        _observe("failed", 0)
        return empty_result("unavailable", reason="timeout", protocol="mcp")


async def lookup_via_mcp_async(principal: Principal, query: str, settings: Settings) -> dict[str, Any]:
    started = time.perf_counter()
    url = _endpoint(settings)
    token = mint_delegation(
        principal,
        audience=AUD_MCP,
        key=settings.interop_signing_key,
        service_id=SERVICE_API,
        ttl_seconds=settings.interop_token_ttl_seconds,
    )
    headers = {"Authorization": f"Bearer {token}"}
    inject(headers)
    timeout = httpx2.Timeout(settings.mcp_tool_timeout_seconds)
    with span(
        "interop",
        protocol="mcp",
        operation="call_tool",
        service_id=SERVICE_API,
        tool_name="lookup_knowledge",
        role=principal.role,
    ) as client_span:
        try:
            async with httpx2.AsyncClient(
                headers=headers,
                timeout=timeout,
                follow_redirects=False,
                trust_env=False,
            ) as http:
                from mcp import Client
                from mcp.client.streamable_http import streamable_http_client

                transport = streamable_http_client(url, http_client=http)
                async with Client(transport, read_timeout_seconds=settings.mcp_tool_timeout_seconds) as client:
                    listed = await client.list_tools()
                    names = {tool.name for tool in listed.tools}
                    if not names <= _ALLOWED_TOOLS or "lookup_knowledge" not in names:
                        raise McpClientError("unexpected_tools")
                    raw = await client.call_tool(
                        "lookup_knowledge",
                        {"query": query[:400], "limit": MAX_LIMIT},
                    )
                    payload = _payload(raw)
                    payload["protocol_version"] = str(getattr(client, "protocol_version", "") or "")
        except McpClientError:
            client_span.set(outcome="failed", error_category="remote_unavailable")
            _observe("failed", _ms(started))
            raise
        except Exception as exc:
            client_span.set(outcome="failed", error_category=_error_category(exc))
            _observe("failed", _ms(started))
            raise McpClientError(_error_category(exc)) from exc
        outcome = _span_outcome(str(payload.get("outcome") or ""))
        client_span.set(outcome=outcome, tool_outcome=_tool_outcome(str(payload.get("outcome") or "")))
        _observe(outcome, _ms(started))
        return payload


def _endpoint(settings: Settings) -> str:
    url = (settings.mcp_knowledge_url or "").strip()
    parts = urlsplit(url)
    allowed = {item.strip() for item in settings.interop_allowed_hosts.split(",") if item.strip()}
    if parts.scheme not in {"http", "https"} or parts.hostname not in allowed or parts.username:
        raise McpClientError("untrusted_url")
    if not url.endswith("/mcp"):
        raise McpClientError("untrusted_url")
    return url


def _payload(result: Any) -> dict[str, Any]:
    structured = getattr(result, "structured_content", None) or getattr(result, "structuredContent", None)
    if isinstance(structured, dict):
        return structured
    blocks = getattr(result, "content", None) or []
    for block in blocks:
        text = getattr(block, "text", None)
        if isinstance(text, str) and text.startswith("{"):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                return parsed
    if getattr(result, "is_error", False) or getattr(result, "isError", False):
        return empty_result("unavailable", reason="tool_error", protocol="mcp")
    return empty_result("unavailable", reason="empty", protocol="mcp")


def _run(coro: Any, timeout: float) -> Any:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result(timeout=timeout)


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _observe(outcome: str, duration_ms: int) -> None:
    metrics.INTEROP_LATENCY.labels(protocol="mcp", operation="call_tool", outcome=outcome).observe(duration_ms)


def _span_outcome(outcome: str) -> str:
    if outcome == "evidence":
        return "success"
    if outcome in {"denied", "malformed"}:
        return "denied"
    if outcome == "cancelled":
        return "cancelled"
    return "failed"


def _tool_outcome(outcome: str) -> str:
    if outcome == "evidence":
        return "success"
    if outcome == "denied":
        return "denied"
    return "error"


def _error_category(exc: Exception) -> str:
    name = type(exc).__name__.casefold()
    if "timeout" in name:
        return "timeout"
    return "remote_unavailable"
