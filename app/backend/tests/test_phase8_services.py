"""ADK reviewer and LangGraph evidence agent as separate processes."""

from __future__ import annotations

import httpx

from kp.interop import AUD_ADK, SERVICE_API
from kp.interop.delegation import mint_delegation
from kp.security.rbac import Principal
from tests.phase8_support import SIGNING_KEY, ServiceProcess, free_port

MANAGER = Principal("u-mgr", "category_manager")
CANARY = "CANARY-SECRET-REBATE-991"


def test_adk_process_delegates_to_langgraph_process():
    retail_port = free_port()
    adk_port = free_port()
    retail = ServiceProcess(
        "kp.interop.a2a_server",
        retail_port,
        extra=["--public-url", f"http://127.0.0.1:{retail_port}"],
        env={"INTEROP_TEST_HOOKS": "1"},
    )
    retail.wait_ready(timeout=30)
    reviewer = ServiceProcess(
        "kp.interop.adk_service",
        adk_port,
        env={
            "A2A_DELEGATION_ENABLED": "true",
            "A2A_RETAIL_URL": f"http://127.0.0.1:{retail_port}",
            "OTEL_SERVICE_NAME": "kp-adk-reviewer",
            "OTEL_SDK_DISABLED": "true",
        },
    )
    try:
        health = reviewer.wait_ready(timeout=45)
        assert health["service_id"] == "svc-adk-reviewer"
        assert retail.wait_ready()["service_id"] == "svc-langgraph-retail"
        before = httpx.get(f"{retail.base_url}/internal/lookup-count", timeout=2, trust_env=False).json()["lookups"]
        token = mint_delegation(MANAGER, audience=AUD_ADK, key=SIGNING_KEY, service_id=SERVICE_API)
        response = httpx.post(
            f"{reviewer.base_url}/internal/supplier-review",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"message": "What supplier payment terms apply?", "request_id": "phase8-adk-1"},
            timeout=30,
            trust_env=False,
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["service_id"] == "svc-adk-reviewer"
        assert body["citations"][0]["doc_id"] == "sup-pol-002"
        assert CANARY not in response.text
        after = httpx.get(f"{retail.base_url}/internal/lookup-count", timeout=2, trust_env=False).json()["lookups"]
        assert after == before + 1
    finally:
        reviewer_log = reviewer.stop()
        retail_log = retail.stop()
    rendered = reviewer_log + retail_log
    assert CANARY not in rendered
    assert SIGNING_KEY not in rendered
    assert "What supplier payment terms apply?" not in rendered
