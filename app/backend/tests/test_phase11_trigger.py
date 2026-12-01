"""Phase 11: read-only supplier-policy review on the in-memory bus and run ledger."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from evals.feedback.redact import RedactionError, redact_spans_to_candidate
from evals.feedback_cli import main as feedback_main
from kp.agents.registry import AgentKillSwitchError
from kp.config import get_settings
from kp.deps import get_container
from kp.domain.nodes import DocumentNode
from kp.infrastructure.feature_flags import FLAG_KILL_SWITCH
from kp.interop import SERVICE_ADK
from kp.interop.supplier_corpus import load_supplier_corpus
from kp.main import app
from kp.runs.errors import GatewayUnavailable, UnsupportedAction
from kp.runs.models import (
    ACTION_KIND,
    SUPPLIER_REVIEW_ACTION,
    SUPPLIER_REVIEW_ROLE,
    SUPPLIER_REVIEWER_AGENT_ID,
    RunCreate,
)
from kp.security.rbac import Principal
from kp.streaming.bounds import Bounds
from kp.streaming.pipeline import KnowledgeStream
from kp.streaming.trigger import PolicyChangeTrigger, ReviewCapped

MANAGER = {"Authorization": "Bearer manager"}
COMPLIANCE = Principal("u-comp", "compliance_officer")
SUPPLIER = "supplier-fixture"


@pytest.fixture
def container():
    get_settings.cache_clear()
    get_container.cache_clear()
    holder = get_container()
    yield holder
    get_container.cache_clear()
    get_settings.cache_clear()


def _policy(**overrides) -> DocumentNode:
    source = next(item for item in load_supplier_corpus() if item.doc_id == "sup-pol-002")
    fields = {
        "doc_id": source.doc_id,
        "title": source.title,
        "corpus": "supplier-policy",
        "classification": source.classification,
        "allowed_roles": list(source.allowed_roles),
        "text": source.text,
    }
    fields.update(overrides)
    return DocumentNode(**fields)


def _stream() -> KnowledgeStream:
    return KnowledgeStream(bounds=Bounds(batch_size=8, max_batches=4, time_budget_s=5, max_concurrency=1))


def _publish(stream: KnowledgeStream, supplier_id: str = SUPPLIER, **overrides) -> dict:
    stream.publish_document(_policy(**overrides), supplier_id=supplier_id)
    stream.drain()
    return next(
        event
        for event in reversed(stream.store.outbox_in_order())
        if event["event_type"] == "supplier_policy.changed" and event["supplier_id"] == supplier_id
    )


def _trigger(container, stream: KnowledgeStream) -> PolicyChangeTrigger:
    return PolicyChangeTrigger(stream, container.run_service)


def test_http_create_still_rejects_the_readonly_action(container):
    with TestClient(app) as client:
        denied = client.post(
            "/v1/agent-runs",
            headers={**MANAGER, "Idempotency-Key": "idem-readonly-http"},
            json={
                "agent_id": SUPPLIER_REVIEWER_AGENT_ID,
                "action_kind": SUPPLIER_REVIEW_ACTION,
                "policy_query": "Review the published supplier policy version.",
            },
        )
        assert denied.status_code == 422
        allowed = client.post(
            "/v1/agent-runs",
            headers={**MANAGER, "Idempotency-Key": "idem-ack-still-works"},
            json={
                "agent_id": "engineering-policy-reviewer",
                "action_kind": ACTION_KIND,
                "policy_query": "Does this specification comply if it adds a direct Gemini client?",
            },
        )
        assert allowed.status_code == 202
    with pytest.raises(UnsupportedAction):
        container.run_service.create(
            Principal("u-mgr", "category_manager"),
            RunCreate(
                agent_id=SUPPLIER_REVIEWER_AGENT_ID,
                action_kind=SUPPLIER_REVIEW_ACTION,
                policy_query="Review the published supplier policy version.",
                session_id=None,
                idempotency_key="idem-direct-call",
                correlation_id="corr",
                request_id="req",
            ),
        )


def test_watermark_then_one_mock_run_and_a_duplicate_is_the_same_row(container):
    stream = _stream()
    stream.publish_document(_policy(), supplier_id=SUPPLIER)
    trigger = _trigger(container, stream)
    pending = next(
        event
        for event in stream.store.outbox_in_order()
        if event["event_type"] == "supplier_policy.changed"
    )
    assert trigger.consider(pending) is None
    stream.drain()
    event = pending
    poisoned = dict(event)
    poisoned["role"] = "guest"
    poisoned["allowed_roles"] = ["guest"]
    first = trigger.consider(poisoned)
    assert first is not None
    assert first.initiator_user_id == SERVICE_ADK
    assert first.initiator_role == SUPPLIER_REVIEW_ROLE
    assert first.action_kind == SUPPLIER_REVIEW_ACTION
    assert first.correlation_id == event["event_id"]
    assert first.proposal["evaluation_mode"] == "MOCK"
    assert first.proposal["causal_depth"] == 1
    again = trigger.consider(event)
    assert again is not None
    assert again.run_id == first.run_id
    before = len(stream.store.outbox_in_order())
    assert trigger.execute() == 1
    done = container.run_service.store.get(first.run_id)
    assert done is not None
    assert done.status == "succeeded"
    assert done.outcome["evaluation_mode"] == "MOCK"
    assert container.run_service.store.side_effect_count(first.run_id) == 0
    assert len(stream.store.outbox_in_order()) == before
    assert trigger.follow_ups == 0
    audits = container.run_service.store.audits(first.run_id)
    assert any(row["action"] == "create" and row["user_id"] == SERVICE_ADK for row in audits)
    restarted = PolicyChangeTrigger(stream, container.run_service)
    replayed = restarted.consider(event)
    assert replayed is not None
    assert replayed.run_id == first.run_id


def test_stale_revoked_and_unreadable_versions_do_not_start(container):
    stream = _stream()
    trigger = _trigger(container, stream)
    first = _publish(stream)
    _publish(stream)
    assert trigger.consider(first) is None
    revoked_stream = _stream()
    revoked = _publish(revoked_stream)
    revoked_stream.revoke_document(revoked["doc_id"], COMPLIANCE)
    revoked_stream.drain()
    assert _trigger(container, revoked_stream).consider(revoked) is None
    hidden = _stream()
    hidden_event = _publish(hidden, allowed_roles=["compliance_officer"])
    assert _trigger(container, hidden).consider(hidden_event) is None
    nested = dict(_publish(_stream()))
    nested["causal_depth"] = 1
    assert trigger.consider(nested) is None
    assert container.run_service.store.open_action_count(SUPPLIER_REVIEW_ACTION) == 0


def test_caps_kill_switch_and_execution_recheck(container):
    container.settings.supplier_review_max_concurrency = 1
    stream = _stream()
    trigger = _trigger(container, stream)
    first = _publish(stream, supplier_id="supplier-a", doc_id="sup-pol-a")
    second = _publish(stream, supplier_id="supplier-b", doc_id="sup-pol-b")
    created = trigger.consider(first)
    assert created is not None
    with pytest.raises(ReviewCapped):
        trigger.consider(second)
    container.flags.override(FLAG_KILL_SWITCH, True)
    assert trigger.execute() == 1
    failed = container.run_service.store.get(created.run_id)
    assert failed is not None
    assert failed.status == "failed"
    assert failed.error_code == "kill_switch"
    assert container.run_service.store.side_effect_count(created.run_id) == 0
    container.flags.override(FLAG_KILL_SWITCH, False)
    with pytest.raises(AgentKillSwitchError):
        container.flags.override(FLAG_KILL_SWITCH, True)
        _trigger(container, stream).consider(second)
    container.flags.override(FLAG_KILL_SWITCH, False)

    limited = _stream()
    container.settings.agent_run_max_attempts = 1
    limited_trigger = _trigger(container, limited)
    limited_event = _publish(limited, supplier_id="supplier-c", doc_id="sup-pol-c")
    limited_run = limited_trigger.consider(limited_event)
    assert limited_run is not None

    def _down() -> str:
        raise GatewayUnavailable()

    limited_trigger.execute(probe=_down)
    exhausted = container.run_service.store.get(limited_run.run_id)
    assert exhausted is not None
    assert exhausted.status == "failed"
    assert exhausted.error_code == "retry_exhausted"
    assert container.run_service.store.side_effect_count(limited_run.run_id) == 0

    budget = _stream()
    budget_trigger = _trigger(container, budget)
    budget_event = _publish(budget, supplier_id="supplier-d", doc_id="sup-pol-d")
    budget_run = budget_trigger.consider(budget_event)
    assert budget_run is not None
    container.run_service.store._runs[budget_run.run_id].proposal["token_budget"] = 0
    budget_trigger.execute()
    denied_budget = container.run_service.store.get(budget_run.run_id)
    assert denied_budget is not None
    assert denied_budget.error_code == "budget"
    assert container.run_service.store.side_effect_count(budget_run.run_id) == 0

    depth = _stream()
    depth_trigger = _trigger(container, depth)
    depth_event = _publish(depth, supplier_id="supplier-e", doc_id="sup-pol-e")
    depth_run = depth_trigger.consider(depth_event)
    assert depth_run is not None
    container.run_service.store._runs[depth_run.run_id].proposal["causal_depth"] = 2
    depth_trigger.execute()
    denied_depth = container.run_service.store.get(depth_run.run_id)
    assert denied_depth is not None
    assert denied_depth.error_code == "loop_limit"

    late = _stream()
    late_trigger = _trigger(container, late)
    late_event = _publish(late, supplier_id="supplier-f", doc_id="sup-pol-f")
    late_run = late_trigger.consider(late_event)
    assert late_run is not None
    late_trigger.execute(now_fn=lambda: datetime(2099, 1, 1, tzinfo=UTC))
    missed = container.run_service.store.get(late_run.run_id)
    assert missed is not None
    assert missed.status == "failed"
    assert missed.error_code == "deadline"
    assert container.run_service.store.side_effect_count(late_run.run_id) == 0


def test_execution_recheck_denies_a_revoked_head(container):
    stream = _stream()
    trigger = _trigger(container, stream)
    event = _publish(stream)
    run = trigger.consider(event)
    assert run is not None
    stream.revoke_document(event["doc_id"], COMPLIANCE)
    stream.drain()
    trigger.execute()
    done = container.run_service.store.get(run.run_id)
    assert done is not None
    assert done.status == "failed"
    assert done.error_code == "revoked"
    assert container.run_service.store.side_effect_count(run.run_id) == 0


def test_side_effect_constraint_is_unchanged():
    original = Path("kp/runs/migrations/001_agent_runs.sql").read_text(encoding="utf-8")
    added = Path("kp/runs/migrations/002_agent_run_triggers.sql").read_text(encoding="utf-8")
    assert "action_kind = 'record_demo_policy_acknowledgement'" in original
    assert "PRIMARY KEY (event_id, rule_version, agent_id, document_version)" in added
    assert "CREATE TABLE" in added
    assert "side_effect" not in added


def test_sanitized_mock_case_promotes_only_to_a_scratch_file():
    with pytest.raises(RedactionError):
        redact_spans_to_candidate(
            [{"name": "agent", "attrs": {"authorization": "Bearer secret", "mode": "MOCK"}}],
            fixture_ref="supplier.policy_change.readonly",
            mode="MOCK",
        )
    candidate = redact_spans_to_candidate(
        [
            {
                "name": "agent",
                "attrs": {
                    "runtime": "adk",
                    "agent_id": SUPPLIER_REVIEWER_AGENT_ID,
                    "manifest_version": "1.0.0",
                    "gateway_alias": "chat-default",
                    "outcome": "success",
                    "mode": "MOCK",
                },
            }
        ],
        fixture_ref="supplier.policy_change.readonly",
        mode="MOCK",
        citation_count=0,
        outcome_code="no_grounded_citations",
    )
    assert candidate["mode"] == "MOCK"
    scratch = Path(__file__).resolve().parents[3] / "tmp" / "phase11-feedback"
    scratch.mkdir(parents=True, exist_ok=True)
    candidate_path = scratch / "candidate.json"
    review_path = scratch / "review.json"
    golden_path = scratch / "golden.jsonl"
    if golden_path.exists():
        golden_path.unlink()
    candidate_path.write_text(json.dumps(candidate), encoding="utf-8")
    review_path.write_text(
        json.dumps(
            {
                "schema_version": "1",
                "decision": "approve",
                "reviewer": "phase11-simulated",
                "case_id": candidate["case_id"],
                "fixture_version": candidate["fixture_version"],
                "expected_behavior": candidate["expected_behavior"],
                "provenance_ref": "phase11-synthetic",
                "notes": "simulated review",
                "simulated": True,
            }
        ),
        encoding="utf-8",
    )
    assert (
        feedback_main(
            [
                "promote",
                "--candidate",
                str(candidate_path),
                "--review",
                str(review_path),
                "--golden",
                str(golden_path),
            ]
        )
        == 0
    )
    promoted = golden_path.read_text(encoding="utf-8")
    assert "MOCK" in promoted
    assert "Bearer" not in promoted
    assert "net 30" not in promoted
