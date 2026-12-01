"""Create, approve, reject, and cancel platform runs. The worker performs the side effect."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from kp.agents.registry import AgentRegistry
from kp.config import Settings
from kp.infrastructure.feature_flags import FeatureFlagService, FlagEvaluation
from kp.interop import SERVICE_ADK
from kp.runs.errors import (
    ApprovalDenied,
    ApprovalExpired,
    IdempotencyConflict,
    IllegalTransition,
    InvalidRequest,
    ReplayedDecision,
    SideEffectExists,
    StaleDigest,
    UnsupportedAction,
    VersionConflict,
)
from kp.runs.evaluate import require_model_alias
from kp.runs.models import (
    ACTION_KIND,
    APPROVER_ROLE,
    CANCELLED,
    ENTERPRISE_AGENT_ID,
    ENTERPRISE_REPORT_ACTION,
    PATCH_ACTION,
    REJECT_REASONS,
    RESUMING,
    REVIEWER_AGENT_ID,
    SDLC_AGENT_ID,
    SUPPLIER_REVIEW_ACTION,
    SUPPLIER_REVIEW_DEPTH,
    SUPPLIER_REVIEW_QUERY,
    SUPPLIER_REVIEW_ROLE,
    SUPPLIER_REVIEWER_AGENT_ID,
    TERMINAL,
    WAITING_APPROVAL,
    AgentRun,
    RunCreate,
    can_read,
    input_digest,
    request_digest,
)
from kp.security.rbac import Principal

_KEY = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
_SESSION = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class RunService:
    """Admission and human decisions for one synthetic acknowledgement action."""

    def __init__(
        self,
        store,
        registry: AgentRegistry,
        flags: FeatureFlagService,
        settings: Settings,
        *,
        now_fn: Callable[[], datetime] | None = None,
    ):
        self.store = store
        self.registry = registry
        self.flags = flags
        self.settings = settings
        self._now_fn = now_fn

    def create(
        self,
        principal: Principal,
        spec: RunCreate,
        *,
        trigger: dict | None = None,
    ) -> tuple[AgentRun, bool]:
        self._validate_create(spec, triggered=trigger is not None)
        self.registry.require(spec.agent_id)
        if trigger is None:
            if spec.action_kind == ACTION_KIND and spec.agent_id != REVIEWER_AGENT_ID:
                raise UnsupportedAction()
            if spec.action_kind not in {ACTION_KIND, ENTERPRISE_REPORT_ACTION, PATCH_ACTION}:
                raise UnsupportedAction()
        else:
            self._require_trigger(principal, spec, trigger)
        digest = request_digest(
            agent_id=spec.agent_id,
            action_kind=spec.action_kind,
            policy_query=spec.policy_query,
            session_id=spec.session_id,
        )
        existing = self.store.get_by_idem(principal.user_id, spec.idempotency_key)
        if existing is not None:
            if existing.request_digest != digest:
                raise IdempotencyConflict()
            return existing, False
        flags = self._flags(principal, spec.agent_id)
        self._ensure_open(flags, spec.agent_id)
        require_model_alias(spec.agent_id, flags.model_route)
        admitted = self.registry.admit(
            spec.agent_id,
            principal.role,
            model_route=flags.model_route,
            gateway=self.settings.llm_gateway,
        )
        now = self._now()
        run = AgentRun(
            run_id=str(uuid4()),
            status="queued",
            state_version=1,
            idempotency_principal=principal.user_id,
            idempotency_key=spec.idempotency_key,
            request_digest=digest,
            agent_id=admitted.metadata.id,
            manifest_version=admitted.metadata.version,
            runtime=admitted.spec.runtime,
            entrypoint=admitted.spec.entrypoint,
            action_kind=spec.action_kind,
            initiator_user_id=principal.user_id,
            initiator_role=principal.role,
            input_digest=input_digest(action_kind=spec.action_kind, policy_query=spec.policy_query),
            policy_query=spec.policy_query,
            correlation_id=spec.correlation_id,
            request_id=spec.request_id,
            attempt_count=0,
            max_attempts=max(1, int(self.settings.agent_run_max_attempts)),
            deadline_at=now + timedelta(seconds=self.settings.agent_run_deadline_seconds),
            created_at=now,
            updated_at=now,
            session_id=spec.session_id,
        )
        if trigger is not None:
            run.proposal = _readonly_proposal(trigger, principal, self.settings)
        return self.store.create(
            run,
            self._audit(principal, "create", "allow", spec.request_id, flags),
            trigger=trigger,
        )

    def get(self, principal: Principal, run_id: str) -> AgentRun:
        return self._visible(principal, run_id)

    def approve(
        self,
        principal: Principal,
        run_id: str,
        *,
        expected_version: int,
        action_digest: str,
        request_id: str,
    ) -> AgentRun:
        run = self._visible(principal, run_id)
        self._require_approver(principal, run)
        self._require_waiting(run, expected_version, action_digest)
        flags = self._flags(principal, run.agent_id)
        self._ensure_open(flags, run.agent_id)
        if run.approval_expires_at is not None and run.approval_expires_at <= self._now():
            self._expire(run, principal, request_id, flags)
            raise ApprovalExpired()
        require_model_alias(run.agent_id, flags.model_route)
        self.registry.admit(
            run.agent_id,
            principal.role,
            model_route=flags.model_route,
            gateway=self.settings.llm_gateway,
        )
        desired = run.snapshot()
        desired.status = RESUMING
        desired.approved_by_user_id = principal.user_id
        desired.approved_by_role = principal.role
        desired.decision = "approved"
        desired.lease_owner = None
        desired.lease_token = None
        desired.lease_expires_at = None
        return self.store.save(
            desired,
            expected_version=expected_version,
            expected_status=WAITING_APPROVAL,
            require_lease=False,
            lease_token=None,
            now=self._now(),
            event_type="run.approved",
            event_payload={"action_digest": run.action_digest},
            audit=self._audit(principal, "approve", "allow", request_id, flags),
        )

    def reject(
        self,
        principal: Principal,
        run_id: str,
        *,
        expected_version: int,
        action_digest: str,
        reason_code: str,
        request_id: str,
    ) -> AgentRun:
        if reason_code not in REJECT_REASONS:
            raise InvalidRequest()
        run = self._visible(principal, run_id)
        self._require_approver(principal, run)
        self._require_waiting(run, expected_version, action_digest)
        desired = run.snapshot()
        desired.status = CANCELLED
        desired.decision = "rejected"
        desired.cancel_reason = reason_code
        desired.lease_owner = None
        desired.lease_token = None
        desired.lease_expires_at = None
        return self.store.save(
            desired,
            expected_version=expected_version,
            expected_status=WAITING_APPROVAL,
            require_lease=False,
            lease_token=None,
            now=self._now(),
            event_type="run.rejected",
            event_payload={"reason_code": reason_code},
            audit=self._audit(
                principal,
                "reject",
                "deny",
                request_id,
                self._flags(principal, run.agent_id),
                reason_code,
            ),
        )

    def cancel(
        self,
        principal: Principal,
        run_id: str,
        *,
        expected_version: int,
        action_digest: str | None,
        request_id: str,
    ) -> AgentRun:
        run = self._visible(principal, run_id)
        if run.status in TERMINAL:
            raise ReplayedDecision()
        if run.state_version != expected_version:
            raise VersionConflict()
        if run.action_digest and action_digest != run.action_digest:
            raise StaleDigest()
        if self.store.side_effect_count(run.run_id):
            raise SideEffectExists()
        desired = run.snapshot()
        desired.status = CANCELLED
        desired.decision = "cancelled"
        desired.cancel_reason = "cancelled"
        desired.lease_owner = None
        desired.lease_token = None
        desired.lease_expires_at = None
        try:
            return self.store.save(
                desired,
                expected_version=expected_version,
                expected_status=run.status,
                require_lease=False,
                lease_token=None,
                now=self._now(),
                event_type="run.cancelled",
                event_payload={"reason_code": "cancelled"},
                audit=self._audit(principal, "cancel", "deny", request_id, None, "cancelled"),
            )
        except (VersionConflict, IllegalTransition):
            current = self.store.get(run_id)
            if current is not None and current.status in TERMINAL:
                raise ReplayedDecision() from None
            raise

    def _expire(self, run: AgentRun, principal: Principal, request_id: str, flags: FlagEvaluation) -> None:
        desired = run.snapshot()
        desired.status = CANCELLED
        desired.decision = "expired"
        desired.cancel_reason = "expired"
        desired.lease_owner = None
        desired.lease_token = None
        desired.lease_expires_at = None
        try:
            self.store.save(
                desired,
                expected_version=run.state_version,
                expected_status=WAITING_APPROVAL,
                require_lease=False,
                lease_token=None,
                now=self._now(),
                event_type="run.expired",
                event_payload={"reason_code": "expired"},
                audit=self._audit(principal, "expire", "deny", request_id, flags, "expired"),
            )
        except (VersionConflict, IllegalTransition):
            return

    def _visible(self, principal: Principal, run_id: str) -> AgentRun:
        run = self.store.get(run_id)
        if run is None or not can_read(principal.role, principal.user_id, run):
            from kp.runs.errors import RunHidden

            raise RunHidden()
        return run

    def _require_approver(self, principal: Principal, run: AgentRun) -> None:
        if principal.role != APPROVER_ROLE or principal.user_id == run.initiator_user_id:
            raise ApprovalDenied()

    def _require_waiting(self, run: AgentRun, expected_version: int, action_digest: str) -> None:
        if run.status in TERMINAL:
            raise ReplayedDecision()
        if run.status != WAITING_APPROVAL:
            raise IllegalTransition()
        if run.state_version != expected_version:
            raise VersionConflict()
        if not run.action_digest or run.action_digest != action_digest:
            raise StaleDigest()

    def _flags(self, principal: Principal, agent_id: str) -> FlagEvaluation:
        return self.flags.evaluate(agent_id=agent_id, role=principal.role, user_id=principal.user_id)

    @staticmethod
    def _ensure_open(flags: FlagEvaluation, agent_id: str) -> None:
        from kp.agents.registry import AgentKillSwitchError

        if flags.kill_switch or not flags.agent_enabled:
            raise AgentKillSwitchError(agent_id)

    def _require_trigger(self, principal: Principal, spec: RunCreate, trigger: dict) -> None:
        """The service principal is fixed. Roles on the event are not read."""
        if principal.user_id != SERVICE_ADK or principal.role != SUPPLIER_REVIEW_ROLE:
            raise UnsupportedAction()
        if spec.agent_id != SUPPLIER_REVIEWER_AGENT_ID or spec.action_kind != SUPPLIER_REVIEW_ACTION:
            raise UnsupportedAction()
        if spec.policy_query != SUPPLIER_REVIEW_QUERY:
            raise InvalidRequest()
        if int(trigger.get("causal_depth") or 0) != SUPPLIER_REVIEW_DEPTH:
            raise InvalidRequest()
        if int(trigger.get("token_budget") or 0) < 1:
            raise InvalidRequest()
        if trigger.get("agent_id") != spec.agent_id:
            raise InvalidRequest()

    def _validate_create(self, spec: RunCreate, *, triggered: bool = False) -> None:
        if not _KEY.fullmatch(spec.idempotency_key or ""):
            raise InvalidRequest()
        query = (spec.policy_query or "").strip()
        if not query or len(query) > 500:
            raise InvalidRequest()
        if spec.session_id is not None and not _SESSION.fullmatch(spec.session_id):
            raise InvalidRequest()
        if spec.action_kind == ENTERPRISE_REPORT_ACTION:
            if triggered or spec.agent_id != ENTERPRISE_AGENT_ID:
                raise UnsupportedAction()
            return
        if spec.action_kind == PATCH_ACTION:
            if triggered or spec.agent_id != SDLC_AGENT_ID:
                raise UnsupportedAction()
            return
        allowed = SUPPLIER_REVIEW_ACTION if triggered else ACTION_KIND
        if spec.action_kind != allowed:
            raise UnsupportedAction()

    def _audit(
        self,
        principal: Principal,
        action: str,
        decision: str,
        request_id: str,
        flags: FlagEvaluation | None,
        error_code: str = "",
    ) -> dict[str, str]:
        return {
            "request_id": request_id,
            "user_id": principal.user_id,
            "role": principal.role,
            "action": action,
            "acl_decision": decision,
            "flag_provider": flags.provider_status if flags is not None else "",
            "error_code": error_code,
        }

    def _now(self) -> datetime:
        if self._now_fn is not None:
            return self._now_fn()
        return datetime.now(UTC)


def _readonly_proposal(trigger: dict, principal: Principal, settings: Settings) -> dict:
    """Stored context for the execution recheck. Event roles are not copied."""
    return {
        "evaluation_mode": "MOCK",
        "evidence_source": "fixture",
        "evidence_grounded": False,
        "untrusted": True,
        "note": "MOCK read-only review. No model output and no acknowledgement.",
        "doc_id": trigger["doc_id"],
        "document_version": int(trigger["document_version"]),
        "event_id": trigger["event_id"],
        "rule_version": trigger["rule_version"],
        "causal_depth": SUPPLIER_REVIEW_DEPTH,
        "token_budget": int(settings.supplier_review_token_budget),
        "service_id": principal.user_id,
        "supplier_id": trigger.get("supplier_id") or "",
        "documents": [],
        "doc_ids": [],
    }
