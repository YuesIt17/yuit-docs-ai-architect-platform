"""A2A agent-card discovery and task exchange between two processes."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest
from a2a.client import ClientConfig, create_client
from a2a.types.a2a_pb2 import Message, Part, Role, SendMessageRequest

from kp.config import Settings
from kp.interop import AUD_A2A, SERVICE_ADK
from kp.interop.a2a_client import _consume, _from_texts, cancel_supplier_task, delegate_supplier_evidence
from kp.interop.a2a_server import RetailEvidenceExecutor
from kp.interop.delegation import mint_delegation
from kp.security.rbac import Principal
from tests.phase8_support import SIGNING_KEY, ServiceProcess, free_port

MANAGER = Principal("u-mgr", "category_manager")
COMPLIANCE = Principal("u-comp", "compliance_officer")
CANARY = "CANARY-SECRET-REBATE-991"


@pytest.fixture
def retail():
    port = free_port()
    service = ServiceProcess(
        "kp.interop.a2a_server",
        port,
        extra=["--public-url", f"http://127.0.0.1:{port}"],
        env={"INTEROP_TEST_HOOKS": "1"},
    )
    try:
        health = service.wait_ready()
        assert health["service_id"] == "svc-langgraph-retail"
        yield service
    finally:
        log = service.stop()
    assert CANARY not in log
    assert SIGNING_KEY not in log


def _settings(server: ServiceProcess, timeout: float = 8) -> Settings:
    return Settings(
        a2a_delegation_enabled=True,
        a2a_retail_url=server.base_url,
        interop_signing_key=SIGNING_KEY,
        a2a_task_timeout_seconds=timeout,
    )


def _run(coro):
    return asyncio.run(coro)


async def _cancel_during_delay(server: ServiceProcess) -> dict:
    """Read the first task id, cancel, and keep reading until a terminal state."""
    settings = _settings(server, timeout=8)
    token = mint_delegation(MANAGER, audience=AUD_A2A, key=SIGNING_KEY, service_id=SERVICE_ADK)
    headers = {"Authorization": f"Bearer {token}"}
    terminal = {
        "TASK_STATE_COMPLETED",
        "TASK_STATE_FAILED",
        "TASK_STATE_CANCELED",
        "TASK_STATE_REJECTED",
    }
    async with httpx.AsyncClient(
        headers=headers,
        timeout=httpx.Timeout(8),
        follow_redirects=False,
        trust_env=False,
    ) as http:
        client = await create_client(
            server.base_url,
            client_config=ClientConfig(
                streaming=True,
                httpx_client=http,
                supported_protocol_bindings=["JSONRPC"],
            ),
        )
        request = SendMessageRequest(
            message=Message(
                message_id="cancel-once",
                role=Role.ROLE_USER,
                parts=[Part(text="What supplier payment terms apply?")],
            )
        )
        texts: list[str] = []
        state_name = ""
        started = False
        try:
            async for chunk in client.send_message(request):
                task_id, state_name, found = _consume(chunk)
                texts.extend(found)
                if task_id and not started:
                    started = True
                    await cancel_supplier_task(settings, MANAGER, task_id)
                if state_name in terminal and texts:
                    break
        finally:
            closer = getattr(client, "close", None)
            if closer is not None:
                await closer()
    return _from_texts(texts, state_name)


def test_card_discovery_task_and_acl(retail):
    card = httpx.get(f"{retail.base_url}/.well-known/agent-card.json", timeout=2, trust_env=False)
    assert card.status_code == 200
    body = card.json()
    assert body["supportedInterfaces"][0]["protocolVersion"] == "1.0"
    assert body["supportedInterfaces"][0]["url"].startswith(retail.base_url)
    assert SIGNING_KEY not in card.text

    settings = _settings(retail)
    evidence = _run(delegate_supplier_evidence(MANAGER, "What supplier payment terms apply?", settings))
    assert evidence["outcome"] == "evidence"
    assert evidence["task_id"]
    assert evidence["documents"][0]["doc_id"] == "sup-pol-002"
    assert evidence["task_state"] == "TASK_STATE_COMPLETED"

    denied = _run(delegate_supplier_evidence(MANAGER, "What unreleased supplier rebate applies?", settings))
    assert denied["outcome"] == "denied"
    assert denied["documents"] == []
    assert CANARY not in json.dumps(denied)

    allowed = _run(delegate_supplier_evidence(COMPLIANCE, "What unreleased supplier rebate applies?", settings))
    assert allowed["documents"][0]["doc_id"] == "sup-pol-003"

    count_after = httpx.get(f"{retail.base_url}/internal/lookup-count", timeout=2, trust_env=False).json()["lookups"]
    again = _run(
        delegate_supplier_evidence(
            MANAGER,
            "What supplier payment terms apply?",
            settings,
            message_id="same-message-id",
        )
    )
    first = _run(
        delegate_supplier_evidence(
            MANAGER,
            "What supplier payment terms apply?",
            settings,
            message_id="same-message-id",
        )
    )
    count_final = httpx.get(f"{retail.base_url}/internal/lookup-count", timeout=2, trust_env=False).json()["lookups"]
    assert again["outcome"] == "evidence"
    assert first["documents"][0]["doc_id"] == "sup-pol-002"
    assert count_final == count_after + 1

    foreign = httpx.post(
        f"{retail.base_url}/",
        headers={"Authorization": "Bearer forged", "Content-Type": "application/json"},
        content=b"{}",
        timeout=2,
        trust_env=False,
    )
    assert foreign.status_code == 401
    assert CANARY not in foreign.text


def test_timeout_is_not_a_pass():
    port = free_port()
    slow = ServiceProcess(
        "kp.interop.a2a_server",
        port,
        extra=["--public-url", f"http://127.0.0.1:{port}"],
        env={"INTEROP_INJECT_LATENCY_MS": "4000", "INTEROP_TEST_HOOKS": "1"},
    )
    slow.wait_ready()
    try:
        timed = _run(
            delegate_supplier_evidence(
                MANAGER,
                "What supplier payment terms apply?",
                _settings(slow, timeout=0.4),
            )
        )
        assert timed["outcome"] == "unavailable"
        assert timed["reason"] == "timeout"
        assert timed.get("documents") == []
    finally:
        slow.stop()


def test_cancel_before_terminal_is_not_a_pass():
    port = free_port()
    slow = ServiceProcess(
        "kp.interop.a2a_server",
        port,
        extra=["--public-url", f"http://127.0.0.1:{port}"],
        env={"INTEROP_INJECT_LATENCY_MS": "2500"},
    )
    slow.wait_ready()
    try:
        cancelled = _run(_cancel_during_delay(slow))
    finally:
        log = slow.stop()
    assert cancelled["outcome"] == "cancelled"
    assert cancelled.get("documents") == []
    assert CANARY not in json.dumps(cancelled)
    assert SIGNING_KEY not in log


def test_unsupported_tenant_context_is_denied():
    class _Ctx:
        tenant = "synthetic-tenant"
        task_id = "phase8-tenant"
        context_id = "ctx-tenant"
        message = None

        def get_user_input(self) -> str:
            return "What supplier payment terms apply?"

    class _Queue:
        def __init__(self) -> None:
            self.events: list = []

        async def enqueue_event(self, event) -> None:
            self.events.append(event)

    queue = _Queue()
    _run(RetailEvidenceExecutor().execute(_Ctx(), queue))  # type: ignore[arg-type]
    texts = []
    for event in queue.events:
        artifact = getattr(event, "artifact", None)
        for part in getattr(artifact, "parts", None) or []:
            if getattr(part, "text", ""):
                texts.append(part.text)
    rendered = "\n".join(texts)
    assert "unsupported_tenant" in rendered
    assert "sup-pol" not in rendered
    assert CANARY not in rendered
