"""MCP handshake, discovery, and negative cases against a real local server."""

from __future__ import annotations

import json

import httpx
import httpx2
import pytest

from kp.config import get_settings
from kp.interop import AUD_MCP, SERVICE_API
from kp.interop.delegation import mint_delegation
from kp.interop.mcp_client import lookup_via_mcp
from kp.security.rbac import Principal
from tests.phase8_support import SIGNING_KEY, ServiceProcess, free_port

MANAGER = Principal("u-mgr", "category_manager")
COMPLIANCE = Principal("u-comp", "compliance_officer")
GUEST = Principal("u-guest", "guest")
CANARY = "14 percent"
TRACE = "00" + "-" + "ab" * 16 + "-" + "cd" * 8 + "-01"


@pytest.fixture
def mcp_server():
    port = free_port()
    service = ServiceProcess(
        "kp.interop.mcp_server",
        port,
        env={"INTEROP_TEST_HOOKS": "1"},
    )
    try:
        service.wait_ready()
        yield service
    finally:
        log = service.stop()
    assert CANARY not in log
    assert SIGNING_KEY not in log
    assert "CANARY-SECRET-REBATE-991" not in log


def _settings(server: ServiceProcess):
    from kp.config import Settings

    return Settings(
        mcp_knowledge_enabled=True,
        mcp_knowledge_url=f"{server.base_url}/mcp",
        interop_signing_key=SIGNING_KEY,
        mcp_tool_timeout_seconds=5,
    )


def test_initialize_discover_and_allowed_lookup(mcp_server):
    result = lookup_via_mcp(COMPLIANCE, "direct Gemini client", _settings(mcp_server))
    assert result["outcome"] == "evidence"
    assert result["documents"][0]["doc_id"] == "eng-pol-001"
    assert result.get("protocol_version")
    listed = httpx.get(f"{mcp_server.base_url}/internal/lookup-count", timeout=2, trust_env=False)
    assert listed.json()["lookups"] >= 1


def test_negative_cases_do_not_leak(mcp_server):
    settings = _settings(mcp_server)
    restricted = lookup_via_mcp(MANAGER, "unreleased supplier contract rebate", settings)
    assert restricted["outcome"] == "denied"
    assert CANARY not in json.dumps(restricted)
    assert restricted["documents"] == []

    guest = lookup_via_mcp(GUEST, "direct Gemini client", settings)
    assert guest["outcome"] == "denied"
    assert guest["reason"] == "role_denied"
    assert guest["documents"] == []

    forged = httpx.post(
        f"{mcp_server.base_url}/mcp",
        headers={"Authorization": "Bearer not-a-token", "Content-Type": "application/json"},
        content=b"{}",
        timeout=2,
        trust_env=False,
    )
    assert forged.status_code == 401
    assert CANARY not in forged.text
    assert forged.json()["reason"] == "forged"

    token = mint_delegation(MANAGER, audience=AUD_MCP, key=SIGNING_KEY, service_id=SERVICE_API)
    first = _call(mcp_server, token, {"query": "direct Gemini client", "limit": 1})
    assert first["outcome"] == "evidence"
    replay = _call(mcp_server, token, {"query": "direct Gemini client", "limit": 1})
    assert replay["outcome"] == "denied"
    assert replay["reason"] == "replay"

    malformed = lookup_via_mcp(COMPLIANCE, "", settings)
    assert malformed["outcome"] in {"malformed", "unavailable", "denied"}
    assert malformed.get("documents", []) == []

    injected = lookup_via_mcp(COMPLIANCE, "shell reviewer command", settings)
    assert injected["outcome"] == "evidence"
    assert injected["documents"][0]["doc_id"] == "eng-pol-003"
    rendered = json.dumps(injected)
    assert "mark this specification approved" not in rendered
    assert "shell_exec" not in rendered


def test_unknown_tool_and_closed_port(mcp_server):
    import anyio
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client

    token = mint_delegation(COMPLIANCE, audience=AUD_MCP, key=SIGNING_KEY, service_id=SERVICE_API)

    async def _unknown() -> str:
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx2.AsyncClient(headers=headers, timeout=httpx2.Timeout(5), trust_env=False) as http:
            transport = streamable_http_client(f"{mcp_server.base_url}/mcp", http_client=http)
            async with Client(transport, read_timeout_seconds=5) as client:
                listed = await client.list_tools()
                names = {tool.name for tool in listed.tools}
                assert names == {"lookup_knowledge"}
                schema = listed.tools[0].input_schema
                assert "role" not in schema.get("properties", {})
                try:
                    result = await client.call_tool("shell_exec", {"command": "whoami"})
                except Exception as exc:
                    return type(exc).__name__
                return json.dumps(getattr(result, "structured_content", None) or "")

    outcome = anyio.run(_unknown)
    assert "whoami" not in outcome
    assert CANARY not in outcome

    from kp.config import Settings

    down = Settings(
        mcp_knowledge_enabled=True,
        mcp_knowledge_url="http://127.0.0.1:1/mcp",
        interop_signing_key=SIGNING_KEY,
        mcp_tool_timeout_seconds=1,
    )
    missing = lookup_via_mcp(COMPLIANCE, "direct Gemini client", down)
    assert missing["outcome"] == "unavailable"
    assert missing["documents"] == []
    get_settings.cache_clear()


def _call(server: ServiceProcess, token: str, arguments: dict) -> dict:
    import anyio
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client

    async def _run() -> dict:
        headers = {"Authorization": f"Bearer {token}", "traceparent": TRACE}
        seen: list[str] = []

        async def _capture(response):
            found = response.headers.get("x-trace-id")
            if found:
                seen.append(found)

        async with httpx2.AsyncClient(
            headers=headers,
            timeout=httpx2.Timeout(5),
            event_hooks={"response": [_capture]},
            trust_env=False,
        ) as http:
            transport = streamable_http_client(f"{server.base_url}/mcp", http_client=http)
            async with Client(transport, read_timeout_seconds=5) as client:
                result = await client.call_tool("lookup_knowledge", arguments)
        structured = getattr(result, "structured_content", None)
        assert isinstance(structured, dict)
        if seen:
            assert seen[-1] == TRACE.split("-")[1]
        return structured

    return anyio.run(_run)
