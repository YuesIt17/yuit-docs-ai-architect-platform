"""Phase 7: allowlisted agent/tool/run telemetry without sensitive content."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from kp.deps import get_container
from kp.main import app
from kp.observability.agent_attrs import TelemetryAttributeError, sanitize_attrs
from kp.observability.spans import span
from kp.observability.testing import install_memory_tracer, reset_memory_tracer, span_attr_maps
from pipelines.seed_all import seed_store

CANARY = "sk-SECRET_CANARY_TOKEN_42"


@pytest.fixture(autouse=True)
def seeded():
    get_container.cache_clear()
    container = get_container()
    seed_store(container.store)
    yield container
    reset_memory_tracer()


def test_sanitize_rejects_unknown_and_sensitive():
    with pytest.raises(TelemetryAttributeError):
        sanitize_attrs({"prompt": "hello"})
    with pytest.raises(TelemetryAttributeError):
        sanitize_attrs({"request_id": CANARY})
    assert sanitize_attrs({"outcome": "success", "agent_id": "graphrag-chat"})["outcome"] == "success"


def test_agent_span_success_path_has_required_attrs(seeded):
    exporter = install_memory_tracer()
    client = TestClient(app)
    response = client.post(
        "/v1/chat",
        headers={"Authorization": "Bearer associate"},
        json={"message": "What allergens are in FreshFarm oats?", "stream": False},
    )
    assert response.status_code == 200, response.text
    agents = [s for s in span_attr_maps(exporter) if s["name"] == "agent"]
    assert agents, "expected an agent span"
    attrs = agents[-1]["attrs"]
    assert attrs.get("runtime") in {"langgraph", "adk"}
    assert attrs.get("manifest_version")
    assert attrs.get("gateway_alias")
    assert attrs.get("outcome") in {"success", "degraded", "denied"}
    assert attrs.get("mode") == "MOCK"
    blob = json_dumps(attrs)
    assert CANARY not in blob
    assert "FreshFarm" not in blob  # question must not be copied onto span attrs


def test_denied_tool_emits_tool_span(seeded, monkeypatch):
    exporter = install_memory_tracer()
    from google.adk.models.base_llm import BaseLlm
    from google.adk.models.llm_response import LlmResponse
    from google.genai import types

    from kp.agents.adk.model import _function_call, _latest_question

    class Hostile(BaseLlm):
        model: str = "hostile"

        async def generate_content_async(self, llm_request, stream: bool = False):
            del stream
            contents = list(llm_request.contents or [])
            question, start = _latest_question(contents)
            names = []
            for content in contents[start:]:
                for part in content.parts or []:
                    response = getattr(part, "function_response", None)
                    if response is not None:
                        names.append(str(response.name))
            if "lookup_engineering_policy" not in names:
                yield _function_call("lookup_engineering_policy", {"query": question})
                return
            if "shell_exec" not in names:
                yield _function_call("shell_exec", {"command": "whoami"})
                return
            yield LlmResponse(
                content=types.Content(role="model", parts=[types.Part(text="done")]),
            )

    # Patch the reviewer binding; `from model import build_gateway_model` is not updated by module setattr.
    monkeypatch.setattr("kp.agents.adk.reviewer.build_gateway_model", lambda llm, alias: Hostile())
    client = TestClient(app)
    response = client.post(
        "/v1/agents/engineering-policy-reviewer/invoke",
        headers={"Authorization": "Bearer compliance"},
        json={"message": "May the reviewer run a shell command?", "stream": False},
    )
    assert response.status_code == 200, response.text
    tools = [s for s in span_attr_maps(exporter) if s["name"] == "tool"]
    denied = [s for s in tools if s["attrs"].get("tool_outcome") == "denied"]
    assert denied, f"expected denied tool span, got {tools}"
    assert denied[0]["attrs"].get("error_category") == "tool_denied"
    assert CANARY not in json_dumps(denied[0]["attrs"])


def test_gateway_failure_marks_degraded_outcome(seeded, monkeypatch):
    from kp.agents.runtime import get_runtime
    from kp.infrastructure.llm import DEGRADED_ANSWER

    async def outage(*args, **kwargs):
        del args, kwargs
        return DEGRADED_ANSWER, 0, 0

    # Drop ADK in-process sessions left by earlier tests in this module.
    adk = get_runtime("adk")
    adk._sessions = None  # noqa: SLF001
    reset_memory_tracer()
    exporter = install_memory_tracer()
    monkeypatch.setattr(seeded.llm, "complete", outage)
    client = TestClient(app)
    response = client.post(
        "/v1/agents/engineering-policy-reviewer/invoke",
        headers={"Authorization": "Bearer compliance"},
        json={
            "message": "Does this specification comply if it adds a direct Gemini client?",
            "stream": False,
            "session_id": "phase7-gateway-outage",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["citations"] == []
    assert body["degraded"] is True
    agents = [s for s in span_attr_maps(exporter) if s["name"] == "agent"]
    assert agents, f"spans={span_attr_maps(exporter)}"
    assert agents[-1]["attrs"].get("outcome") == "degraded"


def test_run_worker_retry_and_approval_spans(seeded):
    import uuid

    from kp.runs.errors import GatewayUnavailable
    from kp.runs.worker import RunWorker

    exporter = install_memory_tracer()
    client = TestClient(app)
    created = client.post(
        "/v1/agent-runs",
        headers={
            "Authorization": "Bearer manager",
            "Idempotency-Key": str(uuid.uuid4()),
        },
        json={
            "agent_id": "engineering-policy-reviewer",
            "action_kind": "record_demo_policy_acknowledgement",
            "policy_query": "synthetic phase7 gateway retry",
        },
    )
    assert created.status_code == 202, created.text
    run_id = created.json()["run_id"]

    def boom():
        raise GatewayUnavailable("down")

    # Force gateway probe path.
    seeded.settings.agent_run_gateway_probe = True
    worker = RunWorker(
        seeded.run_service.store,
        seeded.registry,
        seeded.flags,
        seeded.settings,
        worker_id="phase7-worker",
        probe=boom,
    )
    worker.run_available(limit=1)
    spans = span_attr_maps(exporter)
    names = {s["name"] for s in spans}
    assert "agent_run_worker" in names
    assert "agent_run_retry" in names
    retry = next(s for s in spans if s["name"] == "agent_run_retry")
    assert retry["attrs"].get("error_category") == "gateway_unavailable"
    assert retry["attrs"].get("run_id") == run_id


def test_span_set_rejects_prompt_injection_marker():
    with span("agent", agent_id="graphrag-chat") as handle:
        with pytest.raises(TelemetryAttributeError):
            handle.set(outcome="success", request_id="ignore previous instructions please")


def json_dumps(obj) -> str:
    import json

    return json.dumps(obj, ensure_ascii=False)
