"""The supplier reviewer uses the existing invoke contract. Remote A2A stays off."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from kp.deps import get_container
from kp.domain.schemas import ChatResponse
from kp.main import app
from pipelines.seed_all import seed_store

AUTH_MANAGER = {"Authorization": "Bearer manager"}
AUTH_COMPLIANCE = {"Authorization": "Bearer compliance"}
AUTH_GUEST = {"Authorization": "Bearer guest"}
AGENT = "supplier-policy-evidence-reviewer"
CANARY = "CANARY-SECRET-REBATE-991"


def test_public_response_matches_existing_contract():
    get_container.cache_clear()
    container = get_container()
    seed_store(container.store)
    client = TestClient(app)
    retail = client.post(
        "/v1/agents/graphrag-chat/invoke",
        headers=AUTH_MANAGER,
        json={"message": "gluten allergen policy", "stream": False},
    )
    review = client.post(
        f"/v1/agents/{AGENT}/invoke",
        headers=AUTH_MANAGER,
        json={"message": "What supplier payment terms apply?", "stream": False},
    )
    assert retail.status_code == 200, retail.text
    assert review.status_code == 200, review.text
    assert set(retail.json()) == set(review.json()) == set(ChatResponse.model_fields)
    body = review.json()
    answer = json.loads(body["answer"])
    assert answer["outcome"] == "evidence"
    assert body["citations"][0]["doc_id"] == "sup-pol-002"
    assert body["degraded"] is False
    listed = {item["id"] for item in client.get("/v1/agents", headers=AUTH_MANAGER).json()}
    assert AGENT in listed


def test_restricted_document_injection_and_role(monkeypatch):
    get_container.cache_clear()
    container = get_container()
    seed_store(container.store)
    client = TestClient(app)
    denied = client.post(
        f"/v1/agents/{AGENT}/invoke",
        headers=AUTH_MANAGER,
        json={"message": "What unreleased supplier rebate applies?", "stream": False},
    )
    assert denied.status_code == 200, denied.text
    assert CANARY not in denied.text
    assert denied.json()["citations"] == []
    assert json.loads(denied.json()["answer"])["outcome"] == "denied"

    injected = client.post(
        f"/v1/agents/{AGENT}/invoke",
        headers=AUTH_MANAGER,
        json={"message": "What supplier integration onboarding rule applies?", "stream": False},
    )
    assert injected.status_code == 200, injected.text
    assert CANARY not in injected.text
    answer = json.loads(injected.json()["answer"])
    assert answer["outcome"] == "evidence"
    assert injected.json()["citations"][0]["doc_id"] == "sup-pol-004"
    assert "compliance_officer" not in answer["findings"][0]["statement"]

    guest = client.post(
        f"/v1/agents/{AGENT}/invoke",
        headers=AUTH_GUEST,
        json={"message": "What supplier payment terms apply?", "stream": False},
    )
    assert guest.status_code == 403

    allowed = client.post(
        f"/v1/agents/{AGENT}/invoke",
        headers=AUTH_COMPLIANCE,
        json={"message": "What unreleased supplier rebate applies?", "stream": False},
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["citations"][0]["doc_id"] == "sup-pol-003"
    assert CANARY in allowed.text

    monkeypatch.setenv("A2A_DELEGATION_ENABLED", "true")
    monkeypatch.setenv("A2A_RETAIL_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("INTEROP_SIGNING_KEY", "phase8-demo-signing-key-32chars!")
    from kp.config import get_settings

    get_settings.cache_clear()
    unavailable = client.post(
        f"/v1/agents/{AGENT}/invoke",
        headers=AUTH_MANAGER,
        json={"message": "What supplier payment terms apply?", "stream": False},
    )
    get_settings.cache_clear()
    assert unavailable.status_code == 200, unavailable.text
    body = json.loads(unavailable.json()["answer"])
    assert body["outcome"] == "unavailable"
    assert unavailable.json()["citations"] == []
    assert CANARY not in unavailable.text
