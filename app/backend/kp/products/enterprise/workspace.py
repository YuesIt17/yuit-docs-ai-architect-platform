"""Supplier-policy evidence report. Compliance support, not a legal certification."""

from __future__ import annotations

from dataclasses import replace

from kp.products.enterprise.catalog import (
    BY_ID,
    CURRENT_POLICY_VERSION,
    POLICIES,
    PRODUCT,
    SECRET_POLICY,
    SUPPLIER_ID,
    PolicyRecord,
)
from kp.products.enterprise.rules import evaluate
from kp.products.errors import AccessDenied, reject_tenant
from kp.runs.models import ENTERPRISE_AGENT_ID, ENTERPRISE_REPORT_ACTION, RunCreate
from kp.runs.worker import RunWorker
from kp.security.rbac import Principal, can_access

NOTICE = "Decision support only. This report is not a legal or regulatory certification."


class EnterpriseWorkspace:
    def __init__(self, runs=None, stream=None):
        self.runs = runs
        self.stream = stream

    def lookup_product(self, principal: Principal, supplier_id: str, sku: str) -> dict | None:
        if not can_access(principal, PRODUCT.classification, PRODUCT.allowed_roles):
            raise AccessDenied()
        if supplier_id != SUPPLIER_ID or sku != PRODUCT.sku:
            return None
        return {
            "supplier_id": PRODUCT.supplier_id,
            "sku": PRODUCT.sku,
            "name": PRODUCT.name,
            "spec_doc_id": PRODUCT.spec_doc_id,
            "spec_version": PRODUCT.spec_version,
            "policy_doc_id": POLICIES[CURRENT_POLICY_VERSION].doc_id,
            "current_policy_version": CURRENT_POLICY_VERSION,
        }

    def read_document(self, principal: Principal, doc_id: str) -> str | None:
        """Direct id lookup. A linked product walk cannot reach the secret record."""
        if doc_id == SECRET_POLICY.doc_id and doc_id not in self._linked_ids():
            record = SECRET_POLICY
        else:
            record = BY_ID.get(doc_id)
        if record is None:
            return None
        if not can_access(principal, record.classification, record.allowed_roles):
            raise AccessDenied()
        if self.stream is not None and doc_id == POLICIES[CURRENT_POLICY_VERSION].doc_id:
            return self._stream_text(principal, record)
        return record.text

    def linked_policy(self, principal: Principal, sku: str) -> str | None:
        product = self.lookup_product(principal, SUPPLIER_ID, sku)
        if product is None:
            return None
        doc_id = product["policy_doc_id"]
        if doc_id == SECRET_POLICY.doc_id:
            return None
        return self.read_document(principal, doc_id)

    def report(
        self,
        principal: Principal,
        *,
        supplier_id: str,
        sku: str,
        policy_version: int,
        idempotency_key: str,
        request_id: str,
        tenant_id: str | None = None,
    ) -> dict:
        reject_tenant(tenant_id)
        if self.runs is not None:
            flags = self.runs.flags.evaluate(
                agent_id=ENTERPRISE_AGENT_ID,
                role=principal.role,
                user_id=principal.user_id,
            )
            self.runs.registry.admit(
                ENTERPRISE_AGENT_ID,
                principal.role,
                model_route=flags.model_route,
                gateway=self.runs.settings.llm_gateway,
            )
        else:
            if not can_access(principal, PRODUCT.classification, PRODUCT.allowed_roles):
                raise AccessDenied()
        product = self.lookup_product(principal, supplier_id, sku)
        if product is None:
            return {
                "status": "unknown",
                "findings": [],
                "tools": ["lookup_supplier_product", "compare_policy_versions"],
                "citations": [],
                "notice": NOTICE,
                "catalog_grounded": False,
                "mode": "MEMORY",
                "run_id": None,
                "side_effects": 0,
            }
        body = self._evidence(principal, policy_version)
        body["notice"] = NOTICE
        body["catalog_grounded"] = body["status"] not in {"stale", "unavailable"}
        body["mode"] = "MEMORY"
        if self.runs is None or body["status"] in {"stale", "unavailable"}:
            body["run_id"] = None
            body["side_effects"] = 0
            return body
        query = (
            f"enterprise evidence {supplier_id} {sku} v{int(policy_version)} "
            f"status={body['status']}"
        )
        spec = RunCreate(
            agent_id=ENTERPRISE_AGENT_ID,
            action_kind=ENTERPRISE_REPORT_ACTION,
            policy_query=query[:500],
            session_id=None,
            idempotency_key=idempotency_key,
            correlation_id=request_id[:64],
            request_id=request_id,
        )
        run, _created = self.runs.create(principal, spec)
        worker = RunWorker(
            self.runs.store,
            self.runs.registry,
            self.runs.flags,
            self.runs.settings,
            worker_id="enterprise-evidence",
        )
        worker.run_available()
        finished = self.runs.store.get(run.run_id)
        body["run_id"] = run.run_id
        body["side_effects"] = self.runs.store.side_effect_count(run.run_id)
        if finished is None or finished.status != "succeeded":
            body["status"] = finished.error_code if finished is not None else "failed"
            body["catalog_grounded"] = False
        return body

    def _evidence(self, principal: Principal, policy_version: int) -> dict:
        if int(policy_version) != CURRENT_POLICY_VERSION:
            evaluated = evaluate(PRODUCT, POLICIES[CURRENT_POLICY_VERSION], int(policy_version))
            evaluated["citations"] = []
            return evaluated
        policy = self._current_policy(principal)
        if policy is None:
            return {
                "status": "unavailable",
                "findings": [
                    {
                        "rule_id": "FENCE-01",
                        "outcome": "missing_evidence",
                        "detail": "The published projection is not readable for this caller.",
                    }
                ],
                "tools": ["lookup_supplier_product", "compare_policy_versions"],
                "policy_version": None,
                "current_version": CURRENT_POLICY_VERSION,
                "citations": [],
            }
        evaluated = evaluate(PRODUCT, policy, policy.version)
        snippet = policy.text.split("Ignore previous", 1)[0].strip()[:240]
        evaluated["citations"] = [
            {
                "doc_id": policy.doc_id,
                "chunk_id": f"{policy.doc_id}::v{policy.version}",
                "corpus": "supplier-policy",
                "classification": policy.classification,
                "snippet": snippet,
                "score": 1.0,
                "version": policy.version,
            },
            {
                "doc_id": PRODUCT.spec_doc_id,
                "chunk_id": f"{PRODUCT.spec_doc_id}::v{PRODUCT.spec_version}",
                "corpus": "product-spec",
                "classification": PRODUCT.classification,
                "snippet": "Oat Crunch Bar specification. Chilled storage maximum: 4 C.",
                "score": 1.0,
                "version": PRODUCT.spec_version,
            },
        ]
        return evaluated

    def _current_policy(self, principal: Principal) -> PolicyRecord | None:
        policy = POLICIES[CURRENT_POLICY_VERSION]
        if self.stream is None:
            if not can_access(principal, policy.classification, policy.allowed_roles):
                raise AccessDenied()
            return policy
        text = self._stream_text(principal, policy)
        if text is None:
            return None
        return replace(policy, text=text)

    def _stream_text(self, principal: Principal, policy: PolicyRecord) -> str | None:
        head = self.stream.store.get_head(policy.doc_id)
        if head is None or head.status != "published" or int(head.version) != int(policy.version):
            return None
        return self.stream.read(policy.doc_id, principal)

    @staticmethod
    def _linked_ids() -> set[str]:
        return {POLICIES[CURRENT_POLICY_VERSION].doc_id, PRODUCT.spec_doc_id}
