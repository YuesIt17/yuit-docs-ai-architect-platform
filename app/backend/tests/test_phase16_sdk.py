"""SDK contract checks against the in-process API. No credentials are logged."""

from __future__ import annotations

import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "sdk" / "python"))

from coraium.client import CoraiumClient, CoraiumError, _parse_sse  # noqa: E402

from kp.config import get_settings  # noqa: E402
from kp.deps import get_container  # noqa: E402
from kp.main import app  # noqa: E402

QUERY = "Does this specification comply if it adds a direct Gemini client?"


class _AppTransport(httpx.BaseTransport):
    """Sync bridge. This httpx build exposes only an async ASGI transport."""

    def __init__(self, token: str):
        self._http = TestClient(app)
        self._http.__enter__()
        self._token = token

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        headers = dict(request.headers)
        headers["authorization"] = f"Bearer {self._token}"
        response = self._http.request(
            request.method,
            request.url.path,
            content=request.content,
            headers=headers,
        )
        return httpx.Response(response.status_code, content=response.content)

    def close(self) -> None:
        self._http.__exit__(None, None, None)


@pytest.fixture
def client():
    get_settings.cache_clear()
    get_container.cache_clear()
    transport = _AppTransport("manager")
    http = httpx.Client(transport=transport, base_url="http://coraium.test")
    sdk = CoraiumClient("http://coraium.test", "manager", timeout=2.0, client=http)
    yield sdk
    sdk.close()
    transport.close()
    get_container.cache_clear()
    get_settings.cache_clear()


def test_discovery_invoke_denial_and_redacted_error(client):
    agents = client.list_agents()
    assert any(item["id"] == "inventory-hint" for item in agents)
    hinted = client.invoke("inventory-hint", "stock")
    assert "12" in hinted["answer"]
    guest_transport = _AppTransport("guest")
    guest = httpx.Client(transport=guest_transport, base_url="http://coraium.test")
    denied = CoraiumClient("http://coraium.test", "guest", client=guest)
    with pytest.raises(CoraiumError) as caught:
        denied.invoke("inventory-hint", "stock")
    assert caught.value.status == 403
    assert "Bearer" not in str(caught.value)
    guest.close()
    guest_transport.close()


def test_timeout_and_authorization_redaction():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/slow"):
            raise httpx.TimeoutException("timed out")
        return httpx.Response(401, text="Authorization: Bearer manager-secret")

    http = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://coraium.test")
    sdk = CoraiumClient("http://coraium.test", "manager-secret", client=http)
    with pytest.raises(CoraiumError) as timed:
        sdk._send("GET", "/slow")
    assert timed.value.status == 504
    assert "manager-secret" not in str(timed.value)
    with pytest.raises(CoraiumError) as denied:
        sdk.list_agents()
    assert denied.value.detail == "redacted"
    assert "manager-secret" not in str(denied.value)


def test_idempotent_run_and_sse_reconnect(client):
    first_status, first = client.create_run(
        agent_id="engineering-policy-reviewer",
        action_kind="record_demo_policy_acknowledgement",
        policy_query=QUERY,
        idempotency_key="sdk-idem-0001",
    )
    second_status, second = client.create_run(
        agent_id="engineering-policy-reviewer",
        action_kind="record_demo_policy_acknowledgement",
        policy_query=QUERY,
        idempotency_key="sdk-idem-0001",
    )
    assert first_status == 202
    assert second_status == 200
    assert first["run_id"] == second["run_id"]
    loaded = client.get_run(first["run_id"])
    assert loaded["run_id"] == first["run_id"]
    events = list(
        _parse_sse(
            iter(
                [
                    'event: meta\ndata: {"request_id": "r1"}\n',
                    "\n",
                    'event: final\ndata: {"answer": "ok"}\n\n',
                ]
            )
        )
    )
    assert events[0][0] == "meta"
    assert events[1][1]["answer"] == "ok"
    again = client.reconnect("inventory-hint", "stock")
    assert "12" in again["answer"]


def test_quickstart_allows_one_request_and_denies_another():
    with TestClient(app) as http:
        allowed = http.post(
            "/v1/agents/inventory-hint/invoke",
            headers={"Authorization": "Bearer manager"},
            json={"message": "stock", "stream": False},
        )
        denied = http.post(
            "/v1/agents/inventory-hint/invoke",
            headers={"Authorization": "Bearer guest"},
            json={"message": "stock", "stream": False},
        )
    assert allowed.status_code == 200
    assert denied.status_code == 403
