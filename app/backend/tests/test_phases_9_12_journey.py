"""One synthetic path across the outbox, the fence, the review, and a sanitized case."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from evals.feedback.redact import redact_spans_to_candidate
from evals.feedback_cli import main as feedback_main
from kp.config import get_settings
from kp.deps import get_container
from kp.domain.nodes import DocumentNode
from kp.interop.supplier_corpus import load_supplier_corpus
from kp.runs.models import SUPPLIER_REVIEW_ACTION
from kp.security.rbac import Principal
from kp.streaming.bounds import Bounds
from kp.streaming.pipeline import KnowledgeStream
from kp.streaming.trigger import PolicyChangeTrigger

COMPLIANCE = Principal("u-comp", "compliance_officer")
READER = Principal("svc-adk-reviewer", "category_manager")


@pytest.fixture
def container():
    get_settings.cache_clear()
    get_container.cache_clear()
    holder = get_container()
    yield holder
    get_container.cache_clear()
    get_settings.cache_clear()


def _policy() -> DocumentNode:
    source = next(item for item in load_supplier_corpus() if item.doc_id == "sup-pol-002")
    return DocumentNode(
        doc_id=source.doc_id,
        title=source.title,
        corpus="supplier-policy",
        classification=source.classification,
        allowed_roles=list(source.allowed_roles),
        text=source.text,
    )


def test_journey_covers_stop_duplicate_revoke_and_a_sanitized_case(container):
    source = _policy()
    stream = KnowledgeStream(bounds=Bounds(batch_size=8, max_batches=4, time_budget_s=5, max_concurrency=1))
    trigger = PolicyChangeTrigger(stream, container.run_service)
    stream.publish_document(source, supplier_id="supplier-fixture")
    event = next(item for item in stream.store.outbox_in_order() if item["event_type"] == "supplier_policy.changed")
    assert event["text"] == source.text
    assert stream.read(source.doc_id, READER) is None
    assert trigger.consider(event) is None

    stream.drain()
    assert stream.read(source.doc_id, READER) == source.text
    link = stream.store.supplier_link("supplier-fixture")
    assert link is not None
    assert link["doc_id"] == source.doc_id
    assert link["status"] == "published"

    run = trigger.consider(event)
    assert run is not None
    assert trigger.execute() == 1
    done = container.run_service.store.get(run.run_id)
    assert done is not None
    assert done.status == "succeeded"
    assert done.action_kind == SUPPLIER_REVIEW_ACTION
    assert done.outcome["evaluation_mode"] == "MOCK"
    assert container.run_service.store.side_effect_count(run.run_id) == 0
    assert trigger.consider(event).run_id == run.run_id

    stream.revoke_document(source.doc_id, COMPLIANCE)
    stream.drain()
    assert stream.read(source.doc_id, READER) is None
    assert trigger.consider(event) is None

    candidate = redact_spans_to_candidate(
        [
            {
                "name": "agent",
                "attrs": {
                    "runtime": "adk",
                    "agent_id": "supplier-policy-evidence-reviewer",
                    "manifest_version": "1.0.0",
                    "gateway_alias": "chat-default",
                    "outcome": "success",
                    "mode": "MOCK",
                },
            }
        ],
        fixture_ref="supplier.policy_change.readonly",
        mode="MOCK",
        outcome_code="no_grounded_citations",
    )
    scratch = Path(__file__).resolve().parents[3] / "tmp" / "phases-9-12-journey"
    scratch.mkdir(parents=True, exist_ok=True)
    candidate_path = scratch / "candidate.json"
    review_path = scratch / "review.json"
    golden_path = scratch / "golden.jsonl"
    candidate_path.write_text(json.dumps(candidate), encoding="utf-8")
    review_path.write_text(
        json.dumps(
            {
                "schema_version": "1",
                "decision": "approve",
                "reviewer": "phases-9-12-simulated",
                "case_id": candidate["case_id"],
                "fixture_version": candidate["fixture_version"],
                "expected_behavior": candidate["expected_behavior"],
                "provenance_ref": "phases-9-12-synthetic",
                "notes": "simulated review",
                "simulated": True,
            }
        ),
        encoding="utf-8",
    )
    if golden_path.exists():
        golden_path.unlink()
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
    assert '"mode": "MOCK"' in promoted or '"mode":"MOCK"' in promoted
    assert source.text not in promoted
