"""Synthetic SDLC review. Patch text is returned only after ledger approval.

Process isolation is not proven, so the patch is never executed.
"""

from __future__ import annotations

import hashlib

from kp.agents.registry import AgentRoleDeniedError
from kp.products.engineering.autoreview import review_spec
from kp.products.engineering.specs import Specification, generate_issue_spec, specification_hash
from kp.products.errors import AccessDenied, IsolationNotProven, NotApproved, reject_tenant
from kp.runs.models import PATCH_ACTION, SDLC_AGENT_ID, RunCreate
from kp.runs.worker import RunWorker
from kp.security.rbac import Principal

_PATCH = """--- a/src/billing.py
+++ b/src/billing.py
@@
 def total(cents: int) -> int:
+    # Synthetic review note: cents are already integral.
     return cents
"""


def render_patch(spec_hash: str) -> str:
    if not spec_hash.startswith("sha256:"):
        raise NotApproved()
    return _PATCH


def execute_patch(patch_text: str) -> None:
    """Isolation is not proven. This function does not start a process."""
    del patch_text
    raise IsolationNotProven(
        "Patch execution is NOT_IMPLEMENTED. Review the patch text manually."
    )


class EngineeringWorkspace:
    def __init__(self, runs=None):
        self.runs = runs

    def context(self, principal: Principal, relative: str, *, tenant_id: str | None = None) -> dict:
        reject_tenant(tenant_id)
        self._admit(principal)
        from kp.products.engineering.files import SecretDenied, read_text

        try:
            text = read_text(relative)
        except SecretDenied as exc:
            return {"status": "denied", "detail": str(exc), "tools": ["read_synthetic_context"]}
        return {
            "status": "ok",
            "path": relative,
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "text": text,
            "untrusted": True,
            "tools": ["read_synthetic_context"],
        }

    def draft_spec(self, principal: Principal, issue_id: str = "ISSUE-14") -> dict:
        self._admit(principal)
        spec = generate_issue_spec(issue_id)
        reviewed = review_spec(spec)
        return {
            "spec": spec.model_dump(),
            "spec_hash": specification_hash(spec),
            "review": reviewed,
            "tools": ["read_synthetic_context", "autoreview_spec"],
        }

    def propose_patch(
        self,
        principal: Principal,
        *,
        idempotency_key: str,
        request_id: str,
        tenant_id: str | None = None,
        spec: Specification | None = None,
    ) -> dict:
        reject_tenant(tenant_id)
        self._admit(principal)
        chosen = spec or generate_issue_spec()
        reviewed = review_spec(chosen)
        spec_hash = specification_hash(chosen)
        if not reviewed["passed"]:
            return {
                "status": "rejected_by_autoreview",
                "run_id": None,
                "spec_hash": spec_hash,
                "review": reviewed,
                "patch": None,
                "executed": False,
                "isolation": "NOT_IMPLEMENTED",
            }
        if self.runs is None:
            return {
                "status": "draft",
                "run_id": None,
                "spec_hash": spec_hash,
                "review": reviewed,
                "patch": None,
                "executed": False,
                "isolation": "NOT_IMPLEMENTED",
            }
        query = f"synthetic patch {chosen.issue_id} {spec_hash}"
        created, _ = self.runs.create(
            principal,
            RunCreate(
                agent_id=SDLC_AGENT_ID,
                action_kind=PATCH_ACTION,
                policy_query=query[:500],
                session_id=None,
                idempotency_key=idempotency_key,
                correlation_id=request_id[:64],
                request_id=request_id,
            ),
        )
        RunWorker(
            self.runs.store,
            self.runs.registry,
            self.runs.flags,
            self.runs.settings,
            worker_id="engineering-sdlc",
        ).run_available()
        run = self.runs.store.get(created.run_id)
        patch = None
        if run is not None and run.status == "succeeded":
            patch = render_patch(spec_hash)
        return {
            "status": None if run is None else run.status,
            "run_id": created.run_id,
            "state_version": None if run is None else run.state_version,
            "action_digest": None if run is None else run.action_digest,
            "spec_hash": spec_hash,
            "review": reviewed,
            "patch": patch,
            "executed": False,
            "isolation": "NOT_IMPLEMENTED",
            "side_effects": self.runs.store.side_effect_count(created.run_id),
        }

    def patch_text(self, principal: Principal, run_id: str, spec_hash: str) -> str:
        self._admit(principal)
        if self.runs is None:
            raise NotApproved()
        run = self.runs.get(principal, run_id)
        if run.status != "succeeded" or not run.action_digest:
            raise NotApproved()
        if spec_hash not in (run.policy_query or ""):
            raise NotApproved()
        effect = self.runs.store.side_effect_count(run.run_id)
        if effect < 1:
            raise NotApproved()
        return render_patch(spec_hash)

    def _admit(self, principal: Principal) -> None:
        if self.runs is None:
            if principal.role not in {"category_manager", "compliance_officer"}:
                raise AccessDenied()
            return
        flags = self.runs.flags.evaluate(
            agent_id=SDLC_AGENT_ID,
            role=principal.role,
            user_id=principal.user_id,
        )
        try:
            self.runs.registry.admit(
                SDLC_AGENT_ID,
                principal.role,
                model_route=flags.model_route,
                gateway=self.runs.settings.llm_gateway,
            )
        except AgentRoleDeniedError as exc:
            raise AccessDenied() from exc
