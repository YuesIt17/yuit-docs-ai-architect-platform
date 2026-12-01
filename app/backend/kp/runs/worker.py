"""Lease worker for durable agent runs. It does not call a model and does not run ingestion."""

from __future__ import annotations

import logging
import signal
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from kp.agents.registry import (
    AgentDisabledError,
    AgentPolicyDeniedError,
    AgentRegistry,
    AgentRoleDeniedError,
    AgentRuntimeUnsupportedError,
)
from kp.config import Settings
from kp.infrastructure.feature_flags import FeatureFlagService, FlagEvaluation
from kp.observability import metrics
from kp.observability.spans import span
from kp.runs.errors import GatewayUnavailable, LeaseLost, VersionConflict, WorkerCrashed
from kp.runs.evaluate import (
    build_proposal,
    digest_matches_proposal,
    probe_gateway,
    require_model_alias,
    side_effect_body,
)
from kp.runs.models import (
    APPROVER_ROLE,
    CANCELLED,
    ENTERPRISE_REPORT_ACTION,
    FAILED,
    RESUMING,
    RUNNING,
    SUPPLIER_REVIEW_ACTION,
    SUPPLIER_REVIEW_DEPTH,
    AgentRun,
)
from kp.security.rbac import Principal

logger = logging.getLogger("kp.runs")

_ADMISSION_ERRORS = (
    AgentPolicyDeniedError,
    AgentRoleDeniedError,
    AgentDisabledError,
    AgentRuntimeUnsupportedError,
)


class RunWorker:
    """Claim due runs, propose from fixtures, and commit one simulated acknowledgement."""

    def __init__(
        self,
        store,
        registry: AgentRegistry,
        flags: FeatureFlagService,
        settings: Settings,
        *,
        worker_id: str = "worker",
        crash_at: str | None = None,
        now_fn: Callable[[], datetime] | None = None,
        probe: Callable[[], str] | None = None,
    ):
        self.store = store
        self.registry = registry
        self.flags = flags
        self.settings = settings
        self.worker_id = worker_id
        self.crash_at = crash_at
        self._now_fn = now_fn
        self.probe = probe
        self.readonly_recheck: Callable[[AgentRun], str] | None = None

    def run_available(self, *, limit: int = 10) -> int:
        """Expire stale approvals, then claim and advance up to `limit` runs."""
        now = self._now()
        self.store.expire_waiting(now)
        handled = 0
        for _ in range(limit):
            run = self.store.claim(self.worker_id, self.settings.agent_run_lease_seconds, self._now())
            if run is None:
                break
            self._dispatch(run)
            handled += 1
        return handled

    def _dispatch(self, run: AgentRun) -> None:
        # Worker spans are new roots correlated by run_id (ledger does not store W3C parents).
        with span(
            "agent_run_worker",
            run_id=run.run_id,
            agent_id=run.agent_id,
            event_type=f"dispatch.{run.status}",
            attempt=run.attempt_count,
            approval_status=self._approval_status(run),
        ) as worker_span:
            try:
                if run.deadline_at <= self._now():
                    self._fail(run, "deadline")
                    worker_span.set(outcome="failed", error_category="deadline")
                    return
                if run.action_kind == SUPPLIER_REVIEW_ACTION:
                    if run.status == RUNNING:
                        self._execute_readonly(run)
                    return
                if run.action_kind == ENTERPRISE_REPORT_ACTION:
                    if run.status == RUNNING:
                        self._execute_enterprise(run)
                    return
                if run.status == RUNNING:
                    self._propose(run)
                elif run.status == RESUMING:
                    self._apply(run)
            except (LeaseLost, VersionConflict):
                worker_span.set(outcome="retry", error_category="lease_lost")
        logger.info("agent run %s lost the lease before commit", run.run_id)
        return

    def _execute_readonly(self, run: AgentRun) -> None:
        """Finish a supplier-policy review. This path does not insert a side effect."""
        flags = self._flags(run)
        if flags.kill_switch or not flags.agent_enabled:
            self._fail(run, "kill_switch", flags)
            return
        proposal = run.proposal or {}
        if int(proposal.get("causal_depth") or 0) != SUPPLIER_REVIEW_DEPTH:
            self._fail(run, "loop_limit", flags)
            return
        if int(proposal.get("token_budget") or 0) < 1:
            self._fail(run, "budget", flags)
            return
        try:
            require_model_alias(run.agent_id, flags.model_route)
            self.registry.admit(
                run.agent_id,
                run.initiator_role,
                model_route=flags.model_route,
                gateway=self.settings.llm_gateway,
            )
        except _ADMISSION_ERRORS:
            self._fail(run, "policy_denied", flags)
            return
        try:
            gateway_status = self._gateway_status()
            metrics.GATEWAY_PROBES.labels(result=gateway_status[:32] or "ok").inc()
        except GatewayUnavailable:
            metrics.GATEWAY_PROBES.labels(result="unavailable").inc()
            self._retry(run, flags)
            return
        decision = "denied"
        if self.readonly_recheck is not None:
            decision = self.readonly_recheck(run)
        if decision != "allow":
            self._fail(run, decision if decision in {"stale", "revoked", "denied"} else "policy_denied", flags)
            return
        desired = run.snapshot()
        desired.status = "succeeded"
        desired.outcome = {
            "evidence_source": "fixture",
            "evidence_grounded": False,
            "evaluation_mode": "MOCK",
            "gateway_status": gateway_status,
            "event_id": proposal.get("event_id"),
            "rule_version": proposal.get("rule_version"),
            "causal_depth": SUPPLIER_REVIEW_DEPTH,
            "token_budget": int(proposal.get("token_budget") or 0),
        }
        desired.lease_owner = None
        desired.lease_token = None
        desired.lease_expires_at = None
        now = self._now()
        self.store.save(
            desired,
            expected_version=run.state_version,
            expected_status=RUNNING,
            require_lease=True,
            lease_token=run.lease_token,
            now=now,
            event_type="run.succeeded",
            event_payload={"event_id": proposal.get("event_id"), "mode": "MOCK"},
            audit=self._audit(run, "commit", "allow", flags),
        )
        self._record_terminal(run, "succeeded", "", now)
        logger.info("agent run %s readonly review succeeded", run.run_id)

    def _execute_enterprise(self, run: AgentRun) -> None:
        """Finish a read-only evidence report. This path does not insert a side effect."""
        flags = self._flags(run)
        if flags.kill_switch or not flags.agent_enabled:
            self._fail(run, "kill_switch", flags)
            return
        if int(self.settings.enterprise_report_token_budget) < 1:
            self._fail(run, "budget", flags)
            return
        try:
            require_model_alias(run.agent_id, flags.model_route)
            self.registry.admit(
                run.agent_id,
                run.initiator_role,
                model_route=flags.model_route,
                gateway=self.settings.llm_gateway,
            )
        except _ADMISSION_ERRORS:
            self._fail(run, "policy_denied", flags)
            return
        desired = run.snapshot()
        desired.status = "succeeded"
        desired.outcome = {
            "evidence_source": "synthetic_catalog",
            "evidence_grounded": False,
            "evaluation_mode": "DETERMINISTIC",
            "executed": False,
            "token_budget": int(self.settings.enterprise_report_token_budget),
        }
        desired.lease_owner = None
        desired.lease_token = None
        desired.lease_expires_at = None
        now = self._now()
        self.store.save(
            desired,
            expected_version=run.state_version,
            expected_status=RUNNING,
            require_lease=True,
            lease_token=run.lease_token,
            now=now,
            event_type="run.succeeded",
            event_payload={"mode": "DETERMINISTIC"},
            audit=self._audit(run, "commit", "allow", flags),
        )
        self._record_terminal(run, "succeeded", "", now)

    def _propose(self, run: AgentRun) -> None:
        self._crash("before_proposal_commit")
        flags = self._flags(run)
        if flags.kill_switch or not flags.agent_enabled:
            self._fail(run, "kill_switch", flags)
            return
        try:
            require_model_alias(run.agent_id, flags.model_route)
            self.registry.admit(
                run.agent_id,
                run.initiator_role,
                model_route=flags.model_route,
                gateway=self.settings.llm_gateway,
            )
        except _ADMISSION_ERRORS:
            self._fail(run, "policy_denied", flags)
            return
        try:
            gateway_status = self._gateway_status()
            metrics.GATEWAY_PROBES.labels(result=gateway_status[:32] or "ok").inc()
        except GatewayUnavailable:
            metrics.GATEWAY_PROBES.labels(result="unavailable").inc()
            self._retry(run, flags)
            return
        principal = Principal(run.initiator_user_id, run.initiator_role)
        proposal, digest = build_proposal(run, principal)
        proposal["gateway_status"] = gateway_status
        desired = run.snapshot()
        desired.status = "waiting_approval"
        desired.proposal = proposal
        desired.action_digest = digest
        desired.approval_expires_at = self._now() + timedelta(seconds=self.settings.agent_run_approval_ttl_seconds)
        desired.lease_owner = None
        desired.lease_token = None
        desired.lease_expires_at = None
        self.store.save(
            desired,
            expected_version=run.state_version,
            expected_status=RUNNING,
            require_lease=True,
            lease_token=run.lease_token,
            now=self._now(),
            event_type="run.waiting_approval",
            event_payload={"action_digest": digest},
            audit=self._audit(run, "propose", "allow", flags),
        )
        logger.info("agent run %s waiting_approval", run.run_id)
        self._crash("after_proposal_commit")

    def _apply(self, run: AgentRun) -> None:
        self._crash("before_side_effect_commit")
        flags = self._flags(run)
        if flags.kill_switch or not flags.agent_enabled:
            self._fail(run, "kill_switch", flags)
            return
        if run.approval_expires_at is not None and run.approval_expires_at <= self._now():
            self._cancel(run, "expired", flags)
            return
        if not digest_matches_proposal(run):
            self._fail(run, "stale_digest", flags)
            return
        if (
            run.approved_by_role != APPROVER_ROLE
            or not run.approved_by_user_id
            or run.approved_by_user_id == run.initiator_user_id
        ):
            self._fail(run, "policy_denied", flags)
            return
        try:
            require_model_alias(run.agent_id, flags.model_route)
            self.registry.admit(
                run.agent_id,
                run.approved_by_role,
                model_route=flags.model_route,
                gateway=self.settings.llm_gateway,
            )
        except _ADMISSION_ERRORS:
            self._fail(run, "policy_denied", flags)
            return
        desired = run.snapshot()
        desired.status = "succeeded"
        desired.outcome = {
            "side_effect_key": f"{run.run_id}:{run.action_kind}",
            "evidence_source": "fixture",
            "evidence_grounded": False,
            "gateway_status": (run.proposal or {}).get("gateway_status", "not_called"),
        }
        desired.lease_owner = None
        desired.lease_token = None
        desired.lease_expires_at = None
        now = self._now()
        self.store.save(
            desired,
            expected_version=run.state_version,
            expected_status=RESUMING,
            require_lease=True,
            lease_token=run.lease_token,
            now=now,
            event_type="run.succeeded",
            event_payload={"action_digest": run.action_digest},
            audit=self._audit(run, "commit", "allow", flags, actor=run.approved_by_user_id or ""),
            side_effect=side_effect_body(run),
        )
        self._record_terminal(run, "succeeded", "", now)
        logger.info("agent run %s succeeded", run.run_id)
        self._crash("after_side_effect_commit")

    def _retry(self, run: AgentRun, flags: FlagEvaluation) -> None:
        with span(
            "agent_run_retry",
            run_id=run.run_id,
            agent_id=run.agent_id,
            event_type="run.retry",
            outcome="retry",
            error_category="gateway_unavailable",
            retry_count=run.attempt_count,
        ):
            if run.attempt_count >= run.max_attempts:
                self._fail(run, "retry_exhausted", flags)
                return
            desired = run.snapshot()
            desired.lease_owner = None
            desired.lease_token = None
            desired.lease_expires_at = datetime(1970, 1, 1, tzinfo=UTC)
            self.store.save(
                desired,
                expected_version=run.state_version,
                expected_status=run.status,
                require_lease=True,
                lease_token=run.lease_token,
                now=self._now(),
                event_type="run.retry",
                event_payload={"error_code": "gateway_unavailable"},
                audit=self._audit(run, "retry", "deny", flags, error_code="gateway_unavailable"),
            )

    def _fail(self, run: AgentRun, code: str, flags: FlagEvaluation | None = None) -> None:
        desired = run.snapshot()
        desired.status = FAILED
        desired.error_code = code
        desired.outcome = {"error_code": code, "evidence_grounded": False}
        desired.lease_owner = None
        desired.lease_token = None
        desired.lease_expires_at = None
        now = self._now()
        self.store.save(
            desired,
            expected_version=run.state_version,
            expected_status=run.status,
            require_lease=True,
            lease_token=run.lease_token,
            now=now,
            event_type="run.failed",
            event_payload={"error_code": code},
            audit=self._audit(run, "fail", "deny", flags, error_code=code),
        )
        self._record_terminal(run, "failed", code, now)
        if code in {"policy_denied", "kill_switch"}:
            metrics.UNAUTHORIZED_BLOCKS.labels(boundary="run", reason=code).inc()
        logger.info("agent run %s failed code=%s", run.run_id, code)

    def _cancel(self, run: AgentRun, reason: str, flags: FlagEvaluation) -> None:
        desired = run.snapshot()
        desired.status = CANCELLED
        desired.decision = reason
        desired.cancel_reason = reason
        desired.lease_owner = None
        desired.lease_token = None
        desired.lease_expires_at = None
        now = self._now()
        self.store.save(
            desired,
            expected_version=run.state_version,
            expected_status=run.status,
            require_lease=True,
            lease_token=run.lease_token,
            now=now,
            event_type="run.expired",
            event_payload={"reason_code": reason},
            audit=self._audit(run, "expire", "deny", flags, error_code=reason),
        )
        self._record_terminal(run, "cancelled", reason, now)
        logger.info("agent run %s cancelled reason=%s", run.run_id, reason)

    def _gateway_status(self) -> str:
        if self.probe is not None:
            return self.probe()
        if not self.settings.agent_run_gateway_probe:
            return "not_called"
        return probe_gateway(self.settings)

    def _approval_status(self, run: AgentRun) -> str:
        if run.status == "waiting_approval":
            return "waiting"
        if run.approved_by_user_id:
            return "approved"
        if run.status == CANCELLED and run.cancel_reason == "expired":
            return "expired"
        return "none"

    def _record_terminal(self, run: AgentRun, status: str, error_code: str, now: datetime) -> None:
        metrics.RUN_TERMINAL.labels(status=status, error_code=error_code or "none").inc()
        created = getattr(run, "created_at", None)
        if created is not None:
            elapsed_ms = max(0.0, (now - created).total_seconds() * 1000.0)
            metrics.RUN_RESULT_LATENCY.observe(elapsed_ms)

    def _flags(self, run: AgentRun) -> FlagEvaluation:
        return self.flags.evaluate(
            agent_id=run.agent_id,
            role=run.initiator_role,
            user_id=run.initiator_user_id,
        )

    def _audit(
        self,
        run: AgentRun,
        action: str,
        decision: str,
        flags: FlagEvaluation | None,
        *,
        error_code: str = "",
        actor: str = "",
    ) -> dict[str, str]:
        return {
            "request_id": run.request_id,
            "user_id": actor or self.worker_id,
            "role": "worker",
            "action": action,
            "acl_decision": decision,
            "flag_provider": flags.provider_status if flags is not None else "",
            "error_code": error_code,
        }

    def _crash(self, point: str) -> None:
        if self.crash_at == point:
            raise WorkerCrashed(point)

    def _now(self) -> datetime:
        if self._now_fn is not None:
            return self._now_fn()
        return datetime.now(UTC)


def main() -> None:
    """Poll the ledger until SIGTERM. Ingestion Celery is a different process."""
    from kp.deps import get_container
    from kp.runs.errors import RunStoreUnavailable

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    stop = False

    def _stop(signum, _frame) -> None:
        nonlocal stop
        stop = True
        logger.info("agent run worker stopping signal=%s", signum)

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    container = get_container()
    settings = container.settings
    worker = RunWorker(
        container.run_service.store,
        container.registry,
        container.flags,
        settings,
        worker_id=settings.otel_service_name,
    )
    logger.info("agent run worker started backend=%s", settings.agent_runs_backend)
    while not stop:
        try:
            worker.run_available()
        except RunStoreUnavailable:
            logger.warning("agent run store unavailable")
        except WorkerCrashed:
            raise
        time.sleep(settings.agent_run_poll_seconds)


if __name__ == "__main__":
    main()
