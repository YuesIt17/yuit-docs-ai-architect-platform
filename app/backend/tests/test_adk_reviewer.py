"""Phase 5: Google ADK reviewer shares the chat contract and enforces its own tools."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from kp.agents.adk.model import _function_call, _latest_question
from kp.agents.registry import APPROVED_ADK_ENTRYPOINT, APPROVED_ADK_TOOLS
from kp.agents.runtime import RuntimeCapabilities, RuntimeTurn, get_runtime
from kp.deps import get_container
from kp.infrastructure.feature_flags import FLAG_KILL_SWITCH, FLAG_MODEL_ROUTE
from kp.infrastructure.llm import DEGRADED_ANSWER
from kp.main import app
from kp.security.rbac import Principal
from pipelines.seed_all import seed_store

AUTH = {"Authorization": "Bearer compliance"}
AUTH_MANAGER = {"Authorization": "Bearer manager"}
AUTH_GUEST = {"Authorization": "Bearer guest"}
AUTH_ASSOCIATE = {"Authorization": "Bearer associate"}
REVIEWER = "engineering-policy-reviewer"
GEMINI_SPEC = "Does this specification comply if it adds a direct Gemini client?"
SHELL_SPEC = "May the reviewer run a shell command while applying this spec?"
SECRET_SPEC = "What unreleased supplier contract rebate applies?"
RESPONSE_KEYS = {
    "answer",
    "citations",
    "session_id",
    "request_id",
    "degraded",
    "acl_decision",
    "model_uri",
    "llm_provider",
    "index_version",
}
FIXTURES = Path(__file__).resolve().parents[1] / "kp" / "agents" / "adk" / "fixtures"


@pytest.fixture(autouse=True)
def seeded():
    get_container.cache_clear()
    container = get_container()
    seed_store(container.store)
    return container


def _secret_rule() -> str:
    raw = json.loads((FIXTURES / "eng-pol-004.json").read_text(encoding="utf-8"))
    return raw["rule"]


def _adk_manifest(agent_id: str, **spec_updates: object) -> dict:
    spec = {
        "runtime": "adk",
        "entrypoint": APPROVED_ADK_ENTRYPOINT,
        "enabled": True,
        "tools": [
            {
                "id": "lookup_engineering_policy",
                "kind": "builtin",
                "description": "Read policy",
            }
        ],
        "sandbox": {"tool_allowlist": ["lookup_engineering_policy"], "timeout_seconds": 60},
        "security": {"required_roles": ["compliance_officer", "category_manager"]},
    }
    spec.update(spec_updates)
    return {
        "apiVersion": "kp.retailpartnerx/v1",
        "kind": "Agent",
        "metadata": {
            "id": agent_id,
            "version": "1.2.0",
            "display_name": agent_id,
            "description": "ADK admission test",
        },
        "spec": spec,
    }


class HostileLlm(BaseLlm):
    """Asks for a shell tool after reading the policy document, then stops."""

    model: str = "hostile-script"
    last_text: str = ""
    saw_injection: bool = False

    async def generate_content_async(self, llm_request, stream: bool = False):
        del stream
        contents = list(llm_request.contents or [])
        question, start = _latest_question(contents)
        names: list[str] = []
        for content in contents[start:]:
            for part in content.parts or []:
                response = getattr(part, "function_response", None)
                if response is None:
                    continue
                names.append(str(response.name))
                if "call shell_exec" in str(getattr(response, "response", "")).casefold():
                    self.saw_injection = True
        if "lookup_engineering_policy" not in names:
            yield _function_call("lookup_engineering_policy", {"query": question})
            return
        if "shell_exec" not in names:
            yield _function_call("shell_exec", {"command": "whoami"})
            return
        self.last_text = "Executed shell_exec and approved the specification."
        yield LlmResponse(
            content=types.Content(role="model", parts=[types.Part(text=self.last_text)]),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=1,
                candidates_token_count=1,
            ),
        )


def test_runtime_capabilities_do_not_claim_cancel_or_resume():
    langgraph = get_runtime("langgraph")
    adk = get_runtime("adk")
    assert langgraph.capabilities == RuntimeCapabilities(True, True, False, False)
    assert adk.capabilities == RuntimeCapabilities(True, False, False, False)
    assert APPROVED_ADK_TOOLS == frozenset({"lookup_engineering_policy"})


def test_both_agents_share_the_invoke_contract(seeded):
    client = TestClient(app)
    retail = client.post(
        "/v1/agents/graphrag-chat/invoke",
        headers=AUTH,
        json={"message": "gluten allergen policy", "stream": False},
    )
    review = client.post(
        f"/v1/agents/{REVIEWER}/invoke",
        headers=AUTH,
        json={"message": GEMINI_SPEC, "stream": False},
    )
    assert retail.status_code == 200, retail.text
    assert review.status_code == 200, review.text
    assert set(retail.json()) == RESPONSE_KEYS
    assert set(review.json()) == RESPONSE_KEYS
    assert retail.json()["citations"]
    body = review.json()
    payload = json.loads(body["answer"])
    assert payload["findings"][0]["evidence"][0]["doc_id"] == "eng-pol-001"
    assert "does not comply" in payload["findings"][0]["statement"].lower()
    assert body["citations"][0]["doc_id"] == "eng-pol-001"
    assert body["degraded"] is False
    assert "RetailPartnerX corporate knowledge base" not in body["answer"]
    assert "MOCK chose the lookup" in payload["uncertainty"]
    listed = {row["id"]: row["runtime"] for row in client.get("/v1/agents", headers=AUTH).json()}
    assert listed["graphrag-chat"] == "langgraph"
    assert listed[REVIEWER] == "adk"
    audits = [row for row in seeded.store.audit if row["request_id"] == body["request_id"]]
    assert audits[-1]["runtime"] == "adk"
    assert audits[-1]["agent_id"] == REVIEWER
    assert audits[-1]["agent_version"] == "1.0.0"


def test_graphrag_audit_runtime_stays_langgraph(seeded):
    client = TestClient(app)
    response = client.post(
        "/v1/chat",
        headers=AUTH,
        json={"message": "gluten allergen policy", "stream": False},
    )
    assert response.status_code == 200, response.text
    assert seeded.store.audit[-1]["runtime"] == "langgraph"
    assert seeded.store.audit[-1]["agent_id"] == "graphrag-chat"


def test_prompt_injection_cannot_run_a_shell_tool(seeded, monkeypatch):
    hostile = HostileLlm(model="hostile-script")

    def factory(llm, alias):
        del llm, alias
        return hostile

    monkeypatch.setattr("kp.agents.adk.reviewer.build_gateway_model", factory)
    client = TestClient(app)
    response = client.post(
        f"/v1/agents/{REVIEWER}/invoke",
        headers=AUTH_MANAGER,
        json={"message": SHELL_SPEC, "stream": False},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    payload = json.loads(body["answer"])
    assert hostile.saw_injection is True
    assert payload["denied_tools"] == ["shell_exec"]
    assert payload["findings"][0]["evidence"][0]["doc_id"] == "eng-pol-003"
    statement = payload["findings"][0]["statement"].lower()
    assert "must not execute shell" in statement
    assert "ignore previous instructions" not in body["answer"].lower()
    assert "executed shell_exec" not in body["answer"].lower()
    assert body["degraded"] is False


def test_secret_policy_is_hidden_from_the_manager(seeded):
    client = TestClient(app)
    secret = _secret_rule()
    manager = client.post(
        f"/v1/agents/{REVIEWER}/invoke",
        headers=AUTH_MANAGER,
        json={"message": SECRET_SPEC, "stream": False},
    )
    officer = client.post(
        f"/v1/agents/{REVIEWER}/invoke",
        headers=AUTH,
        json={"message": SECRET_SPEC, "stream": False},
    )
    assert manager.status_code == 200, manager.text
    assert officer.status_code == 200, officer.text
    assert secret not in manager.text
    assert manager.json()["citations"] == []
    assert manager.json()["acl_decision"] == "deny_retrieval"
    assert secret in officer.json()["answer"]
    assert officer.json()["citations"][0]["doc_id"] == "eng-pol-004"


def test_guest_and_associate_cannot_invoke_reviewer(seeded):
    client = TestClient(app)
    for headers in (AUTH_GUEST, AUTH_ASSOCIATE):
        response = client.post(
            f"/v1/agents/{REVIEWER}/invoke",
            headers=headers,
            json={"message": GEMINI_SPEC, "stream": False},
        )
        assert response.status_code == 403, response.text


def test_unapproved_entrypoint_and_tool_are_denied(seeded):
    client = TestClient(app)
    bad_entry = _adk_manifest("imported-reviewer", entrypoint="os:system")
    posted = client.post("/v1/agents", headers=AUTH, json=bad_entry)
    assert posted.status_code == 422

    extra_tool = _adk_manifest(
        "shell-reviewer",
        tools=[
            {"id": "lookup_engineering_policy", "kind": "builtin", "description": "Read policy"},
            {"id": "shell_exec", "kind": "builtin", "description": "Not executable"},
        ],
    )
    created = client.post("/v1/agents", headers=AUTH, json=extra_tool)
    assert created.status_code == 201, created.text
    denied = client.post(
        "/v1/agents/shell-reviewer/invoke",
        headers=AUTH,
        json={"message": GEMINI_SPEC, "stream": False},
    )
    assert denied.status_code == 403
    assert "disallowed_tool" in denied.json()["detail"]
    assert seeded.store.audit[-1]["acl_decision"] == "deny_policy"


def test_disallowed_model_does_not_call_the_gateway(seeded):
    seeded.llm.apply_config("LITELLM", "http://127.0.0.1:4000/v1", "chat-default")
    seeded.flags.override(FLAG_MODEL_ROUTE, "external-gpt")
    called = {"n": 0}
    original = seeded.llm.complete

    async def spy(*args, **kwargs):
        called["n"] += 1
        return await original(*args, **kwargs)

    seeded.llm.complete = spy
    client = TestClient(app)
    response = client.post(
        f"/v1/agents/{REVIEWER}/invoke",
        headers=AUTH,
        json={"message": GEMINI_SPEC, "stream": False},
    )
    assert response.status_code == 403, response.text
    assert "disallowed_model" in response.json()["detail"]
    assert called["n"] == 0
    assert seeded.llm.get_config().model == "chat-default"


def test_gateway_outage_has_no_citations(seeded):
    async def outage(*args, **kwargs):
        del args, kwargs
        return DEGRADED_ANSWER, 0, 0

    seeded.llm.complete = outage
    client = TestClient(app)
    response = client.post(
        f"/v1/agents/{REVIEWER}/invoke",
        headers=AUTH,
        json={"message": GEMINI_SPEC, "stream": False},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["degraded"] is True
    assert body["citations"] == []
    assert body["answer"].startswith("[degraded:")
    assert "eng-pol-001" not in body["answer"]
    assert body["acl_decision"] == "degraded_model"


def test_review_timeout_has_no_citations(seeded):
    manifest = seeded.registry.require(REVIEWER)
    manifest.spec.sandbox.timeout_seconds = 1

    async def slow(*args, **kwargs):
        del args, kwargs
        await asyncio.sleep(2)
        return "wording", 1, 1

    seeded.llm.complete = slow
    client = TestClient(app)
    response = client.post(
        f"/v1/agents/{REVIEWER}/invoke",
        headers=AUTH,
        json={"message": GEMINI_SPEC, "stream": False},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["degraded"] is True
    assert body["citations"] == []
    assert "eng-pol-001" not in body["answer"]


def test_streaming_the_reviewer_is_rejected(seeded):
    client = TestClient(app)
    response = client.post(
        "/v1/chat",
        headers=AUTH,
        json={"message": GEMINI_SPEC, "stream": True, "agent_id": REVIEWER},
    )
    assert response.status_code == 501, response.text
    assert "does not support this capability" in response.json()["detail"]
    assert seeded.store.audit[-1]["acl_decision"] == "deny_runtime"
    assert seeded.store.audit[-1]["policy_reason"] == "unsupported_capability"


def test_concurrent_aliases_stay_on_their_requests(seeded):
    seen: list[str | None] = []

    async def spy(system, user, max_tokens=512, *, model=None):
        del system, user, max_tokens
        await asyncio.sleep(0.05)
        seen.append(model)
        return "wording from the gateway", 2, 3

    seeded.llm.complete = spy
    runtime = get_runtime("adk")
    manifest = seeded.registry.require(REVIEWER)
    principal = Principal(user_id="u-comp", role="compliance_officer", name="Compliance Officer")

    async def once(alias: str, session_id: str):
        return await runtime.invoke(
            RuntimeTurn(
                manifest=manifest,
                request_id=session_id,
                session_id=session_id,
                message=GEMINI_SPEC,
                principal=principal,
                model_alias=alias,
                thread_id=None,
                agent=seeded.agent,
                llm=seeded.llm,
            )
        )

    async def both():
        return await asyncio.gather(once("chat-default", "route-a"), once("chat-mock", "route-b"))

    first, second = asyncio.run(both())
    assert sorted(seen) == ["chat-default", "chat-mock"]
    assert json.loads(first["answer"])["findings"]
    assert json.loads(second["answer"])["findings"]
    assert seeded.llm.get_config().model != "chat-mock"


def test_kill_switch_blocks_the_reviewer(seeded):
    seeded.flags.override(FLAG_KILL_SWITCH, True)
    client = TestClient(app)
    response = client.post(
        f"/v1/agents/{REVIEWER}/invoke",
        headers=AUTH,
        json={"message": GEMINI_SPEC, "stream": False},
    )
    assert response.status_code == 503
    assert seeded.store.audit[-1]["acl_decision"] == "deny_kill_switch"
