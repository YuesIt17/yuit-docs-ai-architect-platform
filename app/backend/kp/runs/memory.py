"""In-memory run ledger for unit tests and the default process store."""

from __future__ import annotations

import copy
import threading
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

from kp.runs.errors import IdempotencyConflict, LeaseLost, RunMissing, VersionConflict
from kp.runs.models import (
    FAILED,
    QUEUED,
    RESUMING,
    RUNNING,
    TERMINAL,
    WAITING_APPROVAL,
    AgentRun,
    RunEvent,
    assert_transition,
)


class InMemoryRunStore:
    """Process-local ledger. A restart drops it; Postgres is the durable store."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._runs: dict[str, AgentRun] = {}
        self._idem: dict[tuple[str, str], str] = {}
        self._events: dict[str, list[RunEvent]] = {}
        self._effects: dict[str, dict[str, Any]] = {}
        self._audits: dict[str, list[dict[str, Any]]] = {}
        self._triggers: dict[tuple[str, str, str, int], str] = {}

    def ensure(self) -> None:
        return None

    def close(self) -> None:
        return None

    def create(
        self,
        run: AgentRun,
        audit: dict[str, Any],
        trigger: dict | None = None,
    ) -> tuple[AgentRun, bool]:
        with self._lock:
            if trigger is not None:
                existing = self._trigger_run(trigger)
                if existing is not None:
                    return existing, False
            key = (run.idempotency_principal, run.idempotency_key)
            existing_id = self._idem.get(key)
            if existing_id is not None:
                existing = self._runs[existing_id]
                if existing.request_digest != run.request_digest:
                    raise IdempotencyConflict()
                return existing.snapshot(), False
            stored = run.snapshot()
            self._runs[stored.run_id] = stored
            self._idem[key] = stored.run_id
            if trigger is not None:
                self._triggers[self._trigger_key(trigger)] = stored.run_id
            self._append_event(stored, "run.queued", {"status": QUEUED, "state_version": stored.state_version})
            self._append_audit(stored, audit)
            return stored.snapshot(), True

    def get(self, run_id: str) -> AgentRun | None:
        with self._lock:
            run = self._runs.get(run_id)
            return None if run is None else run.snapshot()

    def get_by_idem(self, principal: str, idempotency_key: str) -> AgentRun | None:
        with self._lock:
            run_id = self._idem.get((principal, idempotency_key))
            if run_id is None:
                return None
            return self._runs[run_id].snapshot()

    def claim(self, worker_id: str, lease_seconds: float, now: datetime) -> AgentRun | None:
        with self._lock:
            for _ in range(20):
                due = [run for run in self._runs.values() if _due(run, now)]
                if not due:
                    return None
                due.sort(key=lambda item: (item.created_at, item.run_id))
                run = due[0]
                if run.deadline_at <= now:
                    self._fail(run, "deadline", now)
                    continue
                if run.attempt_count >= run.max_attempts:
                    self._fail(run, "retry_exhausted", now)
                    continue
                previous = run.status
                run.lease_owner = worker_id
                run.lease_token = str(uuid4())
                run.lease_expires_at = now + _seconds(lease_seconds)
                run.attempt_count += 1
                run.updated_at = now
                if previous == QUEUED:
                    assert_transition(QUEUED, RUNNING)
                    run.status = RUNNING
                run.state_version += 1
                self._append_event(
                    run,
                    "run.claimed",
                    {"status": run.status, "state_version": run.state_version},
                )
                self._append_audit(
                    run,
                    {
                        "request_id": run.request_id,
                        "user_id": worker_id,
                        "role": "worker",
                        "action": "claim",
                        "acl_decision": "allow",
                        "flag_provider": "",
                        "error_code": "",
                    },
                )
                return run.snapshot()
            return None

    def save(
        self,
        desired: AgentRun,
        *,
        expected_version: int,
        expected_status: str,
        require_lease: bool,
        lease_token: str | None,
        now: datetime,
        event_type: str,
        event_payload: dict[str, Any],
        audit: dict[str, Any] | None,
        side_effect: dict[str, Any] | None = None,
    ) -> AgentRun:
        with self._lock:
            current = self._runs.get(desired.run_id)
            if current is None:
                raise RunMissing()
            self._check_cas(current, expected_version, expected_status, require_lease, lease_token, now)
            if desired.status != current.status:
                assert_transition(current.status, desired.status)
            current.status = desired.status
            current.action_digest = desired.action_digest
            current.proposal = copy.deepcopy(desired.proposal)
            current.approval_expires_at = desired.approval_expires_at
            current.approved_by_user_id = desired.approved_by_user_id
            current.approved_by_role = desired.approved_by_role
            current.decision = desired.decision
            current.cancel_reason = desired.cancel_reason
            current.error_code = desired.error_code
            current.outcome = copy.deepcopy(desired.outcome)
            current.lease_owner = desired.lease_owner
            current.lease_token = desired.lease_token
            current.lease_expires_at = desired.lease_expires_at
            current.updated_at = now
            current.state_version += 1
            if side_effect is not None:
                self._put_effect(desired.run_id, side_effect, now)
            payload = dict(event_payload)
            payload["status"] = current.status
            payload["state_version"] = current.state_version
            self._append_event(current, event_type, payload)
            if audit is not None:
                self._append_audit(current, audit)
            return current.snapshot()

    def expire_waiting(self, now: datetime) -> int:
        with self._lock:
            due = [
                run.snapshot()
                for run in self._runs.values()
                if run.status == WAITING_APPROVAL
                and run.approval_expires_at is not None
                and run.approval_expires_at <= now
            ]
        changed = 0
        for run in due:
            desired = run.snapshot()
            desired.status = "cancelled"
            desired.decision = "expired"
            desired.cancel_reason = "expired"
            desired.lease_owner = None
            desired.lease_token = None
            desired.lease_expires_at = None
            try:
                self.save(
                    desired,
                    expected_version=run.state_version,
                    expected_status=WAITING_APPROVAL,
                    require_lease=False,
                    lease_token=None,
                    now=now,
                    event_type="run.expired",
                    event_payload={"status": "cancelled", "reason_code": "expired"},
                    audit={
                        "request_id": run.request_id,
                        "user_id": "worker",
                        "role": "worker",
                        "action": "expire",
                        "acl_decision": "deny",
                        "flag_provider": "",
                        "error_code": "expired",
                    },
                )
            except (VersionConflict, LeaseLost, RunMissing):
                continue
            changed += 1
        return changed

    def mark_lease_expired(self, run_id: str, now: datetime) -> None:
        """Test and drill helper. A later save with the old token fails the lease check."""
        with self._lock:
            run = self._runs.get(run_id)
            if run is None or run.status not in {RUNNING, RESUMING}:
                return
            run.lease_expires_at = now

    def events(self, run_id: str, after_seq: int = 0) -> list[RunEvent]:
        with self._lock:
            rows = self._events.get(run_id, [])
            return [event for event in rows if event.seq > after_seq]

    def side_effect_count(self, run_id: str) -> int:
        with self._lock:
            return sum(1 for effect in self._effects.values() if effect["run_id"] == run_id)

    def side_effects(self, run_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return [
                copy.deepcopy(item)
                for item in self._effects.values()
                if item["run_id"] == run_id
            ]

    def audits(self, run_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._audits.get(run_id, []))

    def get_trigger(
        self,
        event_id: str,
        rule_version: str,
        agent_id: str,
        document_version: int,
    ) -> str | None:
        with self._lock:
            return self._triggers.get((event_id, rule_version, agent_id, int(document_version)))

    def open_action_count(self, action_kind: str) -> int:
        with self._lock:
            return sum(
                1
                for run in self._runs.values()
                if run.action_kind == action_kind and run.status not in TERMINAL
            )

    def _trigger_key(self, trigger: dict) -> tuple[str, str, str, int]:
        return (
            str(trigger["event_id"]),
            str(trigger["rule_version"]),
            str(trigger["agent_id"]),
            int(trigger["document_version"]),
        )

    def _trigger_run(self, trigger: dict) -> AgentRun | None:
        run_id = self._triggers.get(self._trigger_key(trigger))
        if run_id is None:
            return None
        return self._runs[run_id].snapshot()

    def _check_cas(
        self,
        current: AgentRun,
        expected_version: int,
        expected_status: str,
        require_lease: bool,
        lease_token: str | None,
        now: datetime,
    ) -> None:
        lease_ok = _lease_matches(current, lease_token, now)
        if current.state_version != expected_version or current.status != expected_status:
            if require_lease and not lease_ok:
                raise LeaseLost()
            raise VersionConflict()
        if require_lease and not lease_ok:
            raise LeaseLost()

    def _fail(self, run: AgentRun, code: str, now: datetime) -> None:
        assert_transition(run.status, FAILED)
        run.status = FAILED
        run.error_code = code
        run.outcome = {"error_code": code}
        run.lease_owner = None
        run.lease_token = None
        run.lease_expires_at = None
        run.updated_at = now
        run.state_version += 1
        self._append_event(
            run,
            "run.failed",
            {"status": FAILED, "state_version": run.state_version, "error_code": code},
        )
        self._append_audit(
            run,
            {
                "request_id": run.request_id,
                "user_id": "worker",
                "role": "worker",
                "action": "fail",
                "acl_decision": "deny",
                "flag_provider": "",
                "error_code": code,
            },
        )

    def _put_effect(self, run_id: str, side_effect: dict[str, Any], now: datetime) -> None:
        key = str(side_effect["side_effect_key"])
        existing = self._effects.get(key)
        if existing is not None:
            if existing["run_id"] != run_id:
                raise VersionConflict()
            return
        self._effects[key] = {
            "side_effect_key": key,
            "run_id": run_id,
            "action_kind": side_effect["action_kind"],
            "action_digest": side_effect["action_digest"],
            "payload": copy.deepcopy(side_effect["payload"]),
            "committed_at": now,
        }

    def _append_event(self, run: AgentRun, event_type: str, payload: dict[str, Any]) -> None:
        rows = self._events.setdefault(run.run_id, [])
        rows.append(
            RunEvent(
                run_id=run.run_id,
                seq=len(rows) + 1,
                event_type=event_type,
                payload=copy.deepcopy(payload),
                created_at=run.updated_at,
            )
        )

    def _append_audit(self, run: AgentRun, audit: dict[str, Any]) -> None:
        row = {
            "run_id": run.run_id,
            "request_id": str(audit.get("request_id") or run.request_id),
            "user_id": str(audit.get("user_id") or ""),
            "role": str(audit.get("role") or ""),
            "action": str(audit.get("action") or ""),
            "acl_decision": str(audit.get("acl_decision") or ""),
            "agent_id": run.agent_id,
            "manifest_version": run.manifest_version,
            "runtime": run.runtime,
            "flag_provider": str(audit.get("flag_provider") or ""),
            "error_code": str(audit.get("error_code") or ""),
            "created_at": run.updated_at,
        }
        self._audits.setdefault(run.run_id, []).append(row)


def _seconds(lease_seconds: float) -> timedelta:
    return timedelta(seconds=lease_seconds)


def _due(run: AgentRun, now: datetime) -> bool:
    if run.status == QUEUED:
        return True
    if run.status == RESUMING and (run.lease_expires_at is None or run.lease_expires_at <= now):
        return True
    if run.status == RUNNING and run.lease_expires_at is not None and run.lease_expires_at <= now:
        return True
    return False


def _lease_matches(run: AgentRun, lease_token: str | None, now: datetime) -> bool:
    if not lease_token or run.lease_token != lease_token:
        return False
    if run.lease_expires_at is not None and run.lease_expires_at <= now:
        return False
    return True
