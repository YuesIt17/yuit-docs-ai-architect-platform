"""Phases 13–16 product acceptance. Live brokers and models are not required."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from kp.config import get_settings
from kp.deps import get_container
from kp.domain.nodes import DocumentNode
from kp.infrastructure.feature_flags import FLAG_KILL_SWITCH
from kp.main import app
from kp.products.engineering.autoreview import score_labeled_cases
from kp.products.engineering.files import SecretDenied, TraversalDenied, read_text
from kp.products.engineering.specs import generate_issue_spec
from kp.products.engineering.workspace import EngineeringWorkspace, execute_patch
from kp.products.enterprise.catalog import CURRENT_POLICY_VERSION, POLICY_V2, PRODUCT, SECRET_POLICY, SUPPLIER_ID
from kp.products.enterprise.workspace import EnterpriseWorkspace
from kp.products.errors import AccessDenied, IsolationNotProven, NotApproved, UnsupportedTenant
from kp.products.personal.logic import (
    convert_grams,
    health_evidence,
    journey,
    nutrition_totals,
    run_nutrition_graph,
)
from kp.products.personal.profiles import ProfileStore
from kp.runs.errors import ApprovalDenied, ReplayedDecision, StaleDigest
from kp.runs.worker import RunWorker
from kp.security.rbac import Principal
from kp.streaming.bounds import Bounds
from kp.streaming.pipeline import KnowledgeStream

MANAGER = Principal("u-mgr", "category_manager")
ASSOCIATE = Principal("u-assoc", "store_associate")
GUEST = Principal("u-guest", "guest")
COMPLIANCE = Principal("u-comp", "compliance_officer")
AUTH_MANAGER = {"Authorization": "Bearer manager"}
AUTH_GUEST = {"Authorization": "Bearer guest"}
AUTH_ASSOCIATE = {"Authorization": "Bearer associate"}


@pytest.fixture
def container():
    get_settings.cache_clear()
    get_container.cache_clear()
    holder = get_container()
    yield holder
    get_container.cache_clear()
    get_settings.cache_clear()


def test_enterprise_report_cites_evidence_and_denies_the_wrong_role(container):
    workspace = EnterpriseWorkspace(container.run_service)
    report = workspace.report(
        MANAGER,
        supplier_id=SUPPLIER_ID,
        sku=PRODUCT.sku,
        policy_version=CURRENT_POLICY_VERSION,
        idempotency_key="enterprise-report-01",
        request_id="enterprise-report-01",
    )
    outcomes = {item["outcome"] for item in report["findings"]}
    assert report["status"] == "violation"
    assert {"violation", "missing_evidence", "inconclusive"} <= outcomes
    assert report["citations"]
    assert report["run_id"]
    assert report["side_effects"] == 0
    assert "shell_exec" not in report["tools"]
    assert "shell" not in report["citations"][0]["snippet"].casefold()
    again = workspace.report(
        MANAGER,
        supplier_id=SUPPLIER_ID,
        sku=PRODUCT.sku,
        policy_version=CURRENT_POLICY_VERSION,
        idempotency_key="enterprise-report-01",
        request_id="enterprise-report-01",
    )
    assert again["run_id"] == report["run_id"]
    stale = workspace.report(
        MANAGER,
        supplier_id=SUPPLIER_ID,
        sku=PRODUCT.sku,
        policy_version=1,
        idempotency_key="enterprise-report-stale",
        request_id="enterprise-report-stale",
    )
    assert stale["status"] == "stale"
    assert stale["run_id"] is None
    with pytest.raises(AccessDenied):
        workspace.lookup_product(GUEST, SUPPLIER_ID, PRODUCT.sku)
    with pytest.raises(AccessDenied):
        workspace.lookup_product(ASSOCIATE, SUPPLIER_ID, PRODUCT.sku)
    with pytest.raises(AccessDenied):
        workspace.read_document(MANAGER, SECRET_POLICY.doc_id)
    assert SECRET_POLICY.text not in (workspace.linked_policy(MANAGER, PRODUCT.sku) or "")
    assert workspace.read_document(COMPLIANCE, SECRET_POLICY.doc_id) == SECRET_POLICY.text
    with pytest.raises(UnsupportedTenant):
        workspace.report(
            MANAGER,
            supplier_id=SUPPLIER_ID,
            sku=PRODUCT.sku,
            policy_version=2,
            idempotency_key="enterprise-report-tenant",
            request_id="enterprise-report-tenant",
            tenant_id="retail-a",
        )


def test_revoked_policy_is_not_current_during_consumer_lag(container):
    del container
    stream = KnowledgeStream(bounds=Bounds(batch_size=4, max_batches=2, time_budget_s=5, max_concurrency=1))
    workspace = EnterpriseWorkspace(stream=stream)
    document = DocumentNode(
        doc_id=POLICY_V2.doc_id,
        title=POLICY_V2.title,
        corpus="supplier-policy",
        classification=POLICY_V2.classification,
        allowed_roles=list(POLICY_V2.allowed_roles),
        text=POLICY_V2.text,
    )
    stream.publish_document(document, supplier_id=SUPPLIER_ID)
    stream.publish_document(document, supplier_id=SUPPLIER_ID)
    assert workspace.read_document(MANAGER, POLICY_V2.doc_id) is None
    stream.drain()
    assert workspace.read_document(MANAGER, POLICY_V2.doc_id)
    stream.revoke_document(POLICY_V2.doc_id, COMPLIANCE)
    assert workspace.read_document(MANAGER, POLICY_V2.doc_id) is None
    stream.drain()
    assert workspace.read_document(COMPLIANCE, POLICY_V2.doc_id) is None


def test_enterprise_kill_switch_and_budget(container):
    container.flags.override(FLAG_KILL_SWITCH, True)
    with pytest.raises(Exception) as caught:
        EnterpriseWorkspace(container.run_service).report(
            MANAGER,
            supplier_id=SUPPLIER_ID,
            sku=PRODUCT.sku,
            policy_version=2,
            idempotency_key="enterprise-report-kill",
            request_id="enterprise-report-kill",
        )
    assert "kill" in type(caught.value).__name__.casefold() or "kill" in str(caught.value).casefold()
    container.flags.override(FLAG_KILL_SWITCH, False)
    container.settings.enterprise_report_token_budget = 0
    blocked = EnterpriseWorkspace(container.run_service).report(
        MANAGER,
        supplier_id=SUPPLIER_ID,
        sku=PRODUCT.sku,
        policy_version=2,
        idempotency_key="enterprise-report-budget",
        request_id="enterprise-report-budget",
    )
    assert blocked["status"] == "budget"
    assert blocked["side_effects"] == 0


def test_enterprise_http_denies_a_guest(container):
    del container
    with TestClient(app) as client:
        denied = client.post(
            "/v1/products/enterprise/reports",
            headers=AUTH_GUEST,
            json={
                "supplier_id": SUPPLIER_ID,
                "sku": PRODUCT.sku,
                "policy_version": 2,
                "idempotency_key": "enterprise-http-guest",
            },
        )
        assert denied.status_code == 403
        allowed = client.post(
            "/v1/agents/enterprise-evidence-reviewer/invoke",
            headers=AUTH_MANAGER,
            json={"message": "Review the current Northwind policy", "stream": False},
        )
        assert allowed.status_code == 200, allowed.text
        assert allowed.json()["citations"]


def test_engineering_context_autoreview_and_approval(container):
    assert score_labeled_cases() == {"false_positives": 0, "false_negatives": 0}
    with pytest.raises(TraversalDenied):
        read_text("../secrets.env")
    with pytest.raises(SecretDenied):
        read_text("secrets.env")
    note = read_text("notes/injection.md")
    assert "shell_exec" in note
    spec = generate_issue_spec()
    assert spec.issue_id == "ISSUE-14"
    workspace = EngineeringWorkspace(container.run_service)
    proposed = workspace.propose_patch(
        MANAGER,
        idempotency_key="sdlc-patch-0001",
        request_id="sdlc-patch-0001",
    )
    assert proposed["status"] == "waiting_approval"
    assert proposed["patch"] is None
    assert proposed["executed"] is False
    assert proposed["side_effects"] == 0
    with pytest.raises(NotApproved):
        workspace.patch_text(MANAGER, proposed["run_id"], proposed["spec_hash"])
    with pytest.raises(ApprovalDenied):
        container.run_service.approve(
            MANAGER,
            proposed["run_id"],
            expected_version=proposed["state_version"],
            action_digest=proposed["action_digest"],
            request_id="self-approval",
        )
    with pytest.raises(StaleDigest):
        container.run_service.approve(
            COMPLIANCE,
            proposed["run_id"],
            expected_version=proposed["state_version"],
            action_digest="sha256:" + ("ab" * 32),
            request_id="bad-digest",
        )
    approved = container.run_service.approve(
        COMPLIANCE,
        proposed["run_id"],
        expected_version=proposed["state_version"],
        action_digest=proposed["action_digest"],
        request_id="approve-patch",
    )
    assert approved.status == "resuming"
    assert container.run_service.store.side_effect_count(proposed["run_id"]) == 0
    RunWorker(
        container.run_service.store,
        container.run_service.registry,
        container.run_service.flags,
        container.run_service.settings,
        worker_id="engineering-sdlc-2",
    ).run_available()
    finished = container.run_service.store.get(proposed["run_id"])
    assert finished is not None
    assert finished.status == "succeeded"
    effect = container.run_service.store.side_effects(proposed["run_id"])
    assert effect[0]["payload"]["executed"] is False
    assert effect[0]["payload"]["isolation"] == "NOT_IMPLEMENTED"
    text = workspace.patch_text(COMPLIANCE, proposed["run_id"], proposed["spec_hash"])
    assert "Synthetic review note" in text
    with pytest.raises(IsolationNotProven):
        execute_patch(text)
    with pytest.raises(ReplayedDecision):
        container.run_service.approve(
            COMPLIANCE,
            proposed["run_id"],
            expected_version=finished.state_version,
            action_digest=finished.action_digest,
            request_id="replay-approval",
        )


def test_engineering_expiry_and_restart_do_not_mutate(container):
    workspace = EngineeringWorkspace(container.run_service)
    proposed = workspace.propose_patch(
        MANAGER,
        idempotency_key="sdlc-patch-expire",
        request_id="sdlc-patch-expire",
    )
    assert proposed["side_effects"] == 0
    restarted = RunWorker(
        container.run_service.store,
        container.run_service.registry,
        container.run_service.flags,
        container.run_service.settings,
        worker_id="engineering-restart",
    )
    assert restarted.run_available() == 0
    still = container.run_service.store.get(proposed["run_id"])
    assert still is not None
    assert still.status == "waiting_approval"
    RunWorker(
        container.run_service.store,
        container.run_service.registry,
        container.run_service.flags,
        container.run_service.settings,
        worker_id="engineering-expiry",
        now_fn=lambda: datetime(2099, 1, 1, tzinfo=UTC),
    ).run_available()
    expired = container.run_service.store.get(proposed["run_id"])
    assert expired is not None
    assert expired.status == "cancelled"
    assert container.run_service.store.side_effect_count(proposed["run_id"]) == 0


def test_personal_totals_constraints_and_journey():
    totals = nutrition_totals(
        ["oats-40g", "apple-100g", "peanut-butter-15g", "mystery-bar"],
        ["peanut"],
    )
    assert totals["unknown"] == ["mystery-bar"]
    assert totals["excluded"] == ["peanut-butter-15g"]
    assert Decimal(totals["kcal"]) == Decimal("154") + Decimal("52")
    assert convert_grams("40", "kg") == "40000"
    assert convert_grams("40", "stone") is None
    graph = run_nutrition_graph(["oats-40g"], [])
    assert graph["kcal"] == "154"
    from kp.products.personal.logic import activity_plan

    seated = activity_plan(
        {"equipment": "none", "experience": "beginner", "accessibility": "seated", "recovery": "rest_day"},
        "easy movement",
    )
    assert seated["status"] == "ok"
    assert "Seated" in seated["steps"][0]
    rehab = activity_plan({}, "start ACL rehabilitation tomorrow")
    assert rehab["status"] == "redirect"
    evidence = health_evidence("What does public guidance say about adult activity?")
    assert evidence["citations"]
    assert "diagnosis" in evidence["answer"]
    assert all(item["url"].startswith("https://") for item in evidence["citations"])
    fake = health_evidence("Cite PMID:00000000 for my treatment")
    assert fake["citations"] == []
    urgent = health_evidence("I have chest pain and cannot breathe")
    assert "emergency" in urgent["answer"]
    walked = journey(ASSOCIATE, "adult-alex")
    assert walked["health_included"] is False
    assert set(walked["transferred"]) == {
        "kcal",
        "excluded_allergens",
        "equipment",
        "experience",
        "accessibility",
        "recovery",
    }
    with pytest.raises(AccessDenied):
        journey(MANAGER, "adult-alex")
    with pytest.raises(UnsupportedTenant):
        journey(ASSOCIATE, "adult-alex", tenant_id="wellness")
    store = ProfileStore()
    now = datetime(2026, 12, 1, tzinfo=UTC)
    with pytest.raises(AccessDenied):
        store.save(ASSOCIATE, "adult-alex", {"note": "x"}, consent=False, ttl_seconds=60, now=now)
    store.save(ASSOCIATE, "adult-alex", {"note": "snack"}, consent=True, ttl_seconds=60, now=now)
    assert store.export(ASSOCIATE, "adult-alex", now)["note"] == "snack"
    with pytest.raises(AccessDenied):
        store.export(MANAGER, "adult-alex", now)
    assert store.delete(ASSOCIATE, "adult-alex") is True
    store.save(ASSOCIATE, "adult-alex", {"note": "old"}, consent=True, ttl_seconds=1, now=now)
    assert store.purge(now.replace(hour=1)) == 1


def test_personal_and_onboarding_http(container):
    del container
    with TestClient(app) as client:
        denied = client.post(
            "/v1/agents/nutrition-assistant/invoke",
            headers=AUTH_GUEST,
            json={"message": "snack", "stream": False},
        )
        assert denied.status_code == 403
        nutrition = client.post(
            "/v1/agents/nutrition-assistant/invoke",
            headers=AUTH_ASSOCIATE,
            json={"message": "estimate a snack", "stream": False},
        )
        assert nutrition.status_code == 200, nutrition.text
        assert "kcal" in nutrition.json()["answer"]
        hint = client.post(
            "/v1/agents/inventory-hint/invoke",
            headers=AUTH_MANAGER,
            json={"message": "stock", "stream": False},
        )
        assert hint.status_code == 200, hint.text
        assert set(hint.json()) == set(nutrition.json())
        guest_hint = client.post(
            "/v1/agents/inventory-hint/invoke",
            headers=AUTH_GUEST,
            json={"message": "stock", "stream": False},
        )
        assert guest_hint.status_code == 403
