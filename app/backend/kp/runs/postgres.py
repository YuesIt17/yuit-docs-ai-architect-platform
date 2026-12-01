"""PostgreSQL run ledger. Schema agent_platform only; see ADR-015."""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from psycopg import errors as pg_errors
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from kp.runs.errors import IdempotencyConflict, LeaseLost, RunMissing, RunStoreUnavailable, VersionConflict
from kp.runs.models import FAILED, QUEUED, RUNNING, AgentRun, RunEvent, assert_transition

_MIGRATIONS = Path(__file__).resolve().parent / "migrations"
_ADVISORY_LOCK = 6150015
_DUE_SQL = """
SELECT * FROM agent_platform.agent_runs
WHERE status = 'queued'
   OR (status = 'resuming' AND (lease_expires_at IS NULL OR lease_expires_at <= %s))
   OR (status = 'running' AND lease_expires_at IS NOT NULL AND lease_expires_at <= %s)
ORDER BY created_at, run_id
FOR UPDATE SKIP LOCKED
LIMIT 1
"""


class PostgresRunStore:
    """Durable ledger. Connections open on first use so a down database fails the request, not import."""

    def __init__(self, dsn: str):
        self._dsn = dsn
        self._pool = ConnectionPool(
            conninfo=dsn,
            min_size=1,
            max_size=4,
            timeout=5,
            open=False,
            kwargs={"row_factory": dict_row},
        )
        self._ready = False
        self._closed = False

    def ensure(self) -> None:
        if self._ready:
            return
        try:
            if self._pool.closed:
                self._pool.open(wait=True, timeout=5)
            self._migrate()
        except RunStoreUnavailable:
            raise
        except Exception as exc:
            raise RunStoreUnavailable() from exc
        self._ready = True

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._pool.close()

    def create(
        self,
        run: AgentRun,
        audit: dict[str, Any],
        trigger: dict | None = None,
    ) -> tuple[AgentRun, bool]:
        self.ensure()
        try:
            with self._pool.connection() as conn:
                try:
                    with conn.transaction():
                        _insert_run(conn, run)
                        _insert_event(
                            conn,
                            run.run_id,
                            "run.queued",
                            {"status": QUEUED, "state_version": run.state_version},
                            run.created_at,
                        )
                        _insert_audit(conn, run, audit, run.created_at)
                        if trigger is not None:
                            _insert_trigger(conn, run.run_id, trigger, run.created_at)
                    return run.snapshot(), True
                except pg_errors.UniqueViolation:
                    conn.rollback()
                    existing = _select_idem(conn, run.idempotency_principal, run.idempotency_key)
                    if existing is None and trigger is not None:
                        existing = _select_trigger(conn, trigger)
                    if existing is None:
                        raise RunStoreUnavailable() from None
                    if existing.request_digest != run.request_digest:
                        raise IdempotencyConflict() from None
                    return existing, False
        except (IdempotencyConflict, RunStoreUnavailable):
            raise
        except pg_errors.OperationalError as exc:
            raise RunStoreUnavailable() from exc

    def get(self, run_id: str) -> AgentRun | None:
        self.ensure()
        try:
            with self._pool.connection() as conn:
                row = conn.execute(
                    "SELECT * FROM agent_platform.agent_runs WHERE run_id = %s",
                    (_uuid(run_id),),
                ).fetchone()
                return None if row is None else _map_run(row)
        except pg_errors.OperationalError as exc:
            raise RunStoreUnavailable() from exc

    def get_by_idem(self, principal: str, idempotency_key: str) -> AgentRun | None:
        self.ensure()
        try:
            with self._pool.connection() as conn:
                return _select_idem(conn, principal, idempotency_key)
        except pg_errors.OperationalError as exc:
            raise RunStoreUnavailable() from exc

    def claim(self, worker_id: str, lease_seconds: float, now: datetime) -> AgentRun | None:
        self.ensure()
        try:
            with self._pool.connection() as conn, conn.transaction():
                for _ in range(20):
                    row = conn.execute(_DUE_SQL, (now, now)).fetchone()
                    if row is None:
                        return None
                    run = _map_run(row)
                    if run.deadline_at <= now or run.attempt_count >= run.max_attempts:
                        code = "deadline" if run.deadline_at <= now else "retry_exhausted"
                        _fail_row(conn, run, code, now)
                        continue
                    token = str(uuid4())
                    new_status = RUNNING if run.status == QUEUED else run.status
                    if new_status != run.status:
                        assert_transition(run.status, new_status)
                    expires = now + timedelta(seconds=lease_seconds)
                    updated = conn.execute(
                        """
                        UPDATE agent_platform.agent_runs
                        SET status = %s,
                            state_version = state_version + 1,
                            lease_owner = %s,
                            lease_token = %s,
                            lease_expires_at = %s,
                            attempt_count = attempt_count + 1,
                            updated_at = %s
                        WHERE run_id = %s AND state_version = %s
                        RETURNING *
                        """,
                        (new_status, worker_id, _uuid(token), expires, now, _uuid(run.run_id), run.state_version),
                    ).fetchone()
                    if updated is None:
                        continue
                    claimed = _map_run(updated)
                    _insert_event(
                        conn,
                        claimed.run_id,
                        "run.claimed",
                        {"status": claimed.status, "state_version": claimed.state_version},
                        now,
                    )
                    _insert_audit(
                        conn,
                        claimed,
                        {
                            "request_id": claimed.request_id,
                            "user_id": worker_id,
                            "role": "worker",
                            "action": "claim",
                            "acl_decision": "allow",
                            "flag_provider": "",
                            "error_code": "",
                        },
                        now,
                    )
                    return claimed
                return None
        except pg_errors.OperationalError as exc:
            raise RunStoreUnavailable() from exc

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
        self.ensure()
        try:
            with self._pool.connection() as conn, conn.transaction():
                row = conn.execute(
                    "SELECT * FROM agent_platform.agent_runs WHERE run_id = %s FOR UPDATE",
                    (_uuid(desired.run_id),),
                ).fetchone()
                if row is None:
                    raise RunMissing()
                current = _map_run(row)
                _check_cas(current, expected_version, expected_status, require_lease, lease_token, now)
                if desired.status != current.status:
                    assert_transition(current.status, desired.status)
                updated = conn.execute(
                    """
                    UPDATE agent_platform.agent_runs
                    SET status = %s,
                        state_version = state_version + 1,
                        action_digest = %s,
                        proposal = %s,
                        approval_expires_at = %s,
                        approved_by_user_id = %s,
                        approved_by_role = %s,
                        decision = %s,
                        cancel_reason = %s,
                        error_code = %s,
                        outcome = %s,
                        lease_owner = %s,
                        lease_token = %s,
                        lease_expires_at = %s,
                        updated_at = %s
                    WHERE run_id = %s AND state_version = %s
                    RETURNING *
                    """,
                    (
                        desired.status,
                        desired.action_digest,
                        _json(desired.proposal),
                        desired.approval_expires_at,
                        desired.approved_by_user_id,
                        desired.approved_by_role,
                        desired.decision,
                        desired.cancel_reason,
                        desired.error_code,
                        _json(desired.outcome),
                        desired.lease_owner,
                        _uuid(desired.lease_token) if desired.lease_token else None,
                        desired.lease_expires_at,
                        now,
                        _uuid(desired.run_id),
                        expected_version,
                    ),
                ).fetchone()
                if updated is None:
                    raise VersionConflict()
                saved = _map_run(updated)
                if side_effect is not None:
                    _insert_effect(conn, desired.run_id, side_effect, now)
                payload = dict(event_payload)
                payload["status"] = saved.status
                payload["state_version"] = saved.state_version
                _insert_event(conn, saved.run_id, event_type, payload, now)
                if audit is not None:
                    _insert_audit(conn, saved, audit, now)
                return saved
        except (RunMissing, VersionConflict, LeaseLost, RunStoreUnavailable):
            raise
        except pg_errors.OperationalError as exc:
            raise RunStoreUnavailable() from exc

    def expire_waiting(self, now: datetime) -> int:
        self.ensure()
        try:
            with self._pool.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT * FROM agent_platform.agent_runs
                    WHERE status = 'waiting_approval'
                      AND approval_expires_at IS NOT NULL
                      AND approval_expires_at <= %s
                    ORDER BY created_at
                    LIMIT 20
                    """,
                    (now,),
                ).fetchall()
        except pg_errors.OperationalError as exc:
            raise RunStoreUnavailable() from exc
        changed = 0
        for row in rows:
            run = _map_run(row)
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
                    expected_status="waiting_approval",
                    require_lease=False,
                    lease_token=None,
                    now=now,
                    event_type="run.expired",
                    event_payload={"reason_code": "expired"},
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
        self.ensure()
        with self._pool.connection() as conn:
            conn.execute(
                """
                UPDATE agent_platform.agent_runs
                SET lease_expires_at = %s, updated_at = %s
                WHERE run_id = %s AND status IN ('running', 'resuming')
                """,
                (now, now, _uuid(run_id)),
            )
            conn.commit()

    def events(self, run_id: str, after_seq: int = 0) -> list[RunEvent]:
        self.ensure()
        with self._pool.connection() as conn:
            rows = conn.execute(
                """
                SELECT run_id, seq, event_type, payload, created_at
                FROM agent_platform.agent_run_events
                WHERE run_id = %s AND seq > %s
                ORDER BY seq
                """,
                (_uuid(run_id), after_seq),
            ).fetchall()
        return [
            RunEvent(
                run_id=str(row["run_id"]),
                seq=int(row["seq"]),
                event_type=row["event_type"],
                payload=dict(row["payload"] or {}),
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def side_effect_count(self, run_id: str) -> int:
        self.ensure()
        with self._pool.connection() as conn:
            row = conn.execute(
                "SELECT count(*) AS n FROM agent_platform.agent_run_side_effects WHERE run_id = %s",
                (_uuid(run_id),),
            ).fetchone()
        return int(row["n"])

    def get_trigger(
        self,
        event_id: str,
        rule_version: str,
        agent_id: str,
        document_version: int,
    ) -> str | None:
        self.ensure()
        with self._pool.connection() as conn:
            row = conn.execute(
                """
                SELECT run_id FROM agent_platform.agent_run_triggers
                WHERE event_id = %s AND rule_version = %s AND agent_id = %s AND document_version = %s
                """,
                (_uuid(event_id), rule_version, agent_id, int(document_version)),
            ).fetchone()
        return None if row is None else str(row["run_id"])

    def open_action_count(self, action_kind: str) -> int:
        self.ensure()
        with self._pool.connection() as conn:
            row = conn.execute(
                """
                SELECT count(*) AS n FROM agent_platform.agent_runs
                WHERE action_kind = %s AND status NOT IN ('succeeded', 'failed', 'cancelled')
                """,
                (action_kind,),
            ).fetchone()
        return int(row["n"])

    def audits(self, run_id: str) -> list[dict[str, Any]]:
        self.ensure()
        with self._pool.connection() as conn:
            rows = conn.execute(
                """
                SELECT request_id, user_id, role, action, acl_decision, agent_id,
                       manifest_version, runtime, flag_provider, error_code, created_at
                FROM agent_platform.agent_run_audit
                WHERE run_id = %s
                ORDER BY audit_id
                """,
                (_uuid(run_id),),
            ).fetchall()
        return [dict(row) for row in rows]

    def _migrate(self) -> None:
        sql = (_MIGRATIONS / "001_agent_runs.sql").read_text(encoding="utf-8")
        with self._pool.connection() as conn:
            conn.execute("SELECT pg_advisory_lock(%s)", (_ADVISORY_LOCK,))
            try:
                conn.execute(sql, prepare=False)
                extra = (_MIGRATIONS / "002_agent_run_triggers.sql").read_text(encoding="utf-8")
                conn.execute(extra, prepare=False)
                patch_kinds = (_MIGRATIONS / "003_patch_side_effect.sql").read_text(encoding="utf-8")
                conn.execute(patch_kinds, prepare=False)
                conn.execute(
                    """
                    INSERT INTO agent_platform.schema_migrations (version)
                    VALUES (%s)
                    ON CONFLICT DO NOTHING
                    """,
                    ("001",),
                )
                conn.execute(
                    """
                    INSERT INTO agent_platform.schema_migrations (version)
                    VALUES (%s)
                    ON CONFLICT DO NOTHING
                    """,
                    ("002",),
                )
                conn.execute(
                    """
                    INSERT INTO agent_platform.schema_migrations (version)
                    VALUES (%s)
                    ON CONFLICT DO NOTHING
                    """,
                    ("003",),
                )
                conn.commit()
            finally:
                conn.execute("SELECT pg_advisory_unlock(%s)", (_ADVISORY_LOCK,))
                conn.commit()


def drop_agent_platform_schema(dsn: str) -> None:
    """Drop only `agent_platform`. Refuses to run unless AGENT_RUN_MIGRATION_DOWN=1."""
    if os.environ.get("AGENT_RUN_MIGRATION_DOWN") != "1":
        raise RuntimeError("refusing to drop agent_platform; set AGENT_RUN_MIGRATION_DOWN=1")
    sql = (_MIGRATIONS / "001_agent_runs_down.sql").read_text(encoding="utf-8")
    from psycopg import connect

    with connect(dsn, autocommit=True) as conn:
        conn.execute(sql)


def _insert_run(conn, run: AgentRun) -> None:
    conn.execute(
        """
        INSERT INTO agent_platform.agent_runs (
            run_id, status, state_version, idempotency_principal, idempotency_key, request_digest,
            agent_id, manifest_version, runtime, entrypoint, action_kind, initiator_user_id,
            initiator_role, input_digest, policy_query, action_digest, proposal, session_id,
            correlation_id, request_id, lease_owner, lease_token, lease_expires_at, attempt_count,
            max_attempts, deadline_at, approval_expires_at, approved_by_user_id, approved_by_role,
            decision, cancel_reason, error_code, outcome, created_at, updated_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s
        )
        """,
        (
            _uuid(run.run_id),
            run.status,
            run.state_version,
            run.idempotency_principal,
            run.idempotency_key,
            run.request_digest,
            run.agent_id,
            run.manifest_version,
            run.runtime,
            run.entrypoint,
            run.action_kind,
            run.initiator_user_id,
            run.initiator_role,
            run.input_digest,
            run.policy_query,
            run.action_digest,
            _json(run.proposal),
            run.session_id,
            run.correlation_id,
            run.request_id,
            run.lease_owner,
            _uuid(run.lease_token) if run.lease_token else None,
            run.lease_expires_at,
            run.attempt_count,
            run.max_attempts,
            run.deadline_at,
            run.approval_expires_at,
            run.approved_by_user_id,
            run.approved_by_role,
            run.decision,
            run.cancel_reason,
            run.error_code,
            _json(run.outcome),
            run.created_at,
            run.updated_at,
        ),
    )


def _select_idem(conn, principal: str, idempotency_key: str) -> AgentRun | None:
    row = conn.execute(
        """
        SELECT * FROM agent_platform.agent_runs
        WHERE idempotency_principal = %s AND idempotency_key = %s
        """,
        (principal, idempotency_key),
    ).fetchone()
    return None if row is None else _map_run(row)


def _fail_row(conn, run: AgentRun, code: str, now: datetime) -> None:
    assert_transition(run.status, FAILED)
    updated = conn.execute(
        """
        UPDATE agent_platform.agent_runs
        SET status = %s,
            state_version = state_version + 1,
            error_code = %s,
            outcome = %s,
            lease_owner = NULL,
            lease_token = NULL,
            lease_expires_at = NULL,
            updated_at = %s
        WHERE run_id = %s AND state_version = %s
        RETURNING *
        """,
        (FAILED, code, Jsonb({"error_code": code}), now, _uuid(run.run_id), run.state_version),
    ).fetchone()
    if updated is None:
        return
    failed = _map_run(updated)
    _insert_event(
        conn,
        failed.run_id,
        "run.failed",
        {"status": FAILED, "state_version": failed.state_version, "error_code": code},
        now,
    )
    _insert_audit(
        conn,
        failed,
        {
            "request_id": failed.request_id,
            "user_id": "worker",
            "role": "worker",
            "action": "fail",
            "acl_decision": "deny",
            "flag_provider": "",
            "error_code": code,
        },
        now,
    )


def _insert_trigger(conn, run_id: str, trigger: dict[str, Any], now: datetime) -> None:
    conn.execute(
        """
        INSERT INTO agent_platform.agent_run_triggers (
            event_id, rule_version, agent_id, document_version, run_id,
            causal_depth, token_budget, created_at
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            _uuid(str(trigger["event_id"])),
            str(trigger["rule_version"]),
            str(trigger["agent_id"]),
            int(trigger["document_version"]),
            _uuid(run_id),
            int(trigger["causal_depth"]),
            int(trigger["token_budget"]),
            now,
        ),
    )


def _select_trigger(conn, trigger: dict[str, Any]) -> AgentRun | None:
    row = conn.execute(
        """
        SELECT runs.*
        FROM agent_platform.agent_run_triggers AS trig
        JOIN agent_platform.agent_runs AS runs ON runs.run_id = trig.run_id
        WHERE trig.event_id = %s AND trig.rule_version = %s
          AND trig.agent_id = %s AND trig.document_version = %s
        """,
        (
            _uuid(str(trigger["event_id"])),
            str(trigger["rule_version"]),
            str(trigger["agent_id"]),
            int(trigger["document_version"]),
        ),
    ).fetchone()
    return None if row is None else _map_run(row)


def _insert_effect(conn, run_id: str, side_effect: dict[str, Any], now: datetime) -> None:
    key = str(side_effect["side_effect_key"])
    try:
        with conn.transaction():
            conn.execute(
                """
                INSERT INTO agent_platform.agent_run_side_effects (
                    side_effect_key, run_id, action_kind, action_digest, payload, committed_at
                ) VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    key,
                    _uuid(run_id),
                    side_effect["action_kind"],
                    side_effect["action_digest"],
                    Jsonb(side_effect["payload"]),
                    now,
                ),
            )
    except pg_errors.UniqueViolation:
        row = conn.execute(
            "SELECT run_id FROM agent_platform.agent_run_side_effects WHERE side_effect_key = %s",
            (key,),
        ).fetchone()
        if row is None or str(row["run_id"]) != run_id:
            raise VersionConflict() from None


def _insert_event(conn, run_id: str, event_type: str, payload: dict[str, Any], now: datetime) -> None:
    seq_row = conn.execute(
        "SELECT COALESCE(MAX(seq), 0) + 1 AS seq FROM agent_platform.agent_run_events WHERE run_id = %s",
        (_uuid(run_id),),
    ).fetchone()
    conn.execute(
        """
        INSERT INTO agent_platform.agent_run_events (run_id, seq, event_type, payload, created_at)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (_uuid(run_id), int(seq_row["seq"]), event_type, Jsonb(payload), now),
    )


def _insert_audit(conn, run: AgentRun, audit: dict[str, Any], now: datetime) -> None:
    conn.execute(
        """
        INSERT INTO agent_platform.agent_run_audit (
            run_id, request_id, user_id, role, action, acl_decision, agent_id,
            manifest_version, runtime, flag_provider, error_code, created_at
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            _uuid(run.run_id),
            str(audit.get("request_id") or run.request_id),
            str(audit.get("user_id") or ""),
            str(audit.get("role") or ""),
            str(audit.get("action") or ""),
            str(audit.get("acl_decision") or ""),
            run.agent_id,
            run.manifest_version,
            run.runtime,
            str(audit.get("flag_provider") or ""),
            str(audit.get("error_code") or ""),
            now,
        ),
    )


def _check_cas(
    current: AgentRun,
    expected_version: int,
    expected_status: str,
    require_lease: bool,
    lease_token: str | None,
    now: datetime,
) -> None:
    lease_ok = bool(lease_token) and current.lease_token == lease_token
    if lease_ok and current.lease_expires_at is not None and current.lease_expires_at <= now:
        lease_ok = False
    if current.state_version != expected_version or current.status != expected_status:
        if require_lease and not lease_ok:
            raise LeaseLost()
        raise VersionConflict()
    if require_lease and not lease_ok:
        raise LeaseLost()


def _map_run(row: dict[str, Any]) -> AgentRun:
    return AgentRun(
        run_id=str(row["run_id"]),
        status=row["status"],
        state_version=int(row["state_version"]),
        idempotency_principal=row["idempotency_principal"],
        idempotency_key=row["idempotency_key"],
        request_digest=row["request_digest"],
        agent_id=row["agent_id"],
        manifest_version=row["manifest_version"],
        runtime=row["runtime"],
        entrypoint=row["entrypoint"],
        action_kind=row["action_kind"],
        initiator_user_id=row["initiator_user_id"],
        initiator_role=row["initiator_role"],
        input_digest=row["input_digest"],
        policy_query=row["policy_query"],
        correlation_id=row["correlation_id"],
        request_id=row["request_id"],
        attempt_count=int(row["attempt_count"]),
        max_attempts=int(row["max_attempts"]),
        deadline_at=row["deadline_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        action_digest=row["action_digest"],
        proposal=row["proposal"],
        session_id=row["session_id"],
        lease_owner=row["lease_owner"],
        lease_token=None if row["lease_token"] is None else str(row["lease_token"]),
        lease_expires_at=row["lease_expires_at"],
        approval_expires_at=row["approval_expires_at"],
        approved_by_user_id=row["approved_by_user_id"],
        approved_by_role=row["approved_by_role"],
        decision=row["decision"],
        cancel_reason=row["cancel_reason"],
        error_code=row["error_code"],
        outcome=row["outcome"],
    )


def _json(value: dict | None):
    if value is None:
        return None
    return Jsonb(value)


def _uuid(value: str) -> UUID:
    return value if isinstance(value, UUID) else UUID(str(value))
