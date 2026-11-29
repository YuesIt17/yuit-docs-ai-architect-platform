"""PostgreSQL proof for restart, fencing, and a single simulated side effect."""

from __future__ import annotations

import os
import threading
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from kp.agents.registry import AgentRegistry
from kp.config import Settings
from kp.infrastructure.feature_flags import FeatureFlagService
from kp.infrastructure.session_memory import psycopg_dsn
from kp.runs.errors import RunStoreUnavailable, WorkerCrashed
from kp.runs.models import FAILED, RUNNING, AgentRun, RunCreate
from kp.runs.postgres import PostgresRunStore, drop_agent_platform_schema
from kp.runs.service import RunService
from kp.runs.worker import RunWorker
from kp.security.rbac import Principal

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_POSTGRES_DSN"), reason="needs TEST_POSTGRES_DSN")

MANAGER = Principal("u-mgr", "category_manager", "Category Manager")
COMPLIANCE = Principal("u-comp", "compliance_officer", "Compliance Officer")
QUERY = "Does this specification comply if it adds a direct Gemini client?"


@pytest.fixture
def stack():
    dsn = psycopg_dsn(os.environ["TEST_POSTGRES_DSN"])
    settings = Settings(
        postgres_dsn=dsn,
        agent_runs_backend="postgres",
        agent_run_lease_seconds=30,
        agent_run_max_attempts=3,
        agent_run_approval_ttl_seconds=900,
        redis_url="redis://127.0.0.1:1/0",
    )
    registry = AgentRegistry.from_settings(settings)
    flags = FeatureFlagService(settings)
    store = PostgresRunStore(dsn)
    service = RunService(store, registry, flags, settings)
    yield service, store, settings, registry, flags
    store.close()


def _spec(query: str = QUERY) -> RunCreate:
    request_id = str(uuid4())
    return RunCreate(
        agent_id="engineering-policy-reviewer",
        action_kind="record_demo_policy_acknowledgement",
        policy_query=query,
        session_id=None,
        idempotency_key=f"pg-{uuid4().hex}",
        correlation_id=request_id,
        request_id=request_id,
    )


def _worker(stack, **kwargs) -> RunWorker:
    service, store, settings, registry, flags = stack
    del service
    return RunWorker(store, registry, flags, settings, worker_id=kwargs.pop("worker_id", "pg-worker"), **kwargs)


def test_down_migration_refuses_without_the_guard():
    with pytest.raises(RuntimeError, match="AGENT_RUN_MIGRATION_DOWN"):
        drop_agent_platform_schema("postgresql://invalid")


def test_unreachable_database_fails_closed():
    store = PostgresRunStore("postgresql://kp:kp@127.0.0.1:1/knowledge?connect_timeout=2")
    try:
        with pytest.raises(RunStoreUnavailable):
            store.get("00000000-0000-0000-0000-000000000000")
    finally:
        store.close()


def test_run_survives_a_new_connection(stack):
    service, store, *_ = stack
    run, created = service.create(MANAGER, _spec())
    assert created is True
    _worker(stack).run_available()
    waiting = store.get(run.run_id)
    assert waiting is not None
    assert waiting.status == "waiting_approval"
    store.close()
    restarted = PostgresRunStore(psycopg_dsn(os.environ["TEST_POSTGRES_DSN"]))
    try:
        again = restarted.get(run.run_id)
        assert again is not None
        assert again.status == "waiting_approval"
        assert len(restarted.events(run.run_id)) >= 2
        assert len(restarted.audits(run.run_id)) >= 1
        assert restarted.side_effect_count(run.run_id) == 0
    finally:
        restarted.close()


def test_crash_before_and_after_the_side_effect_inserts_once(stack):
    service, store, settings, *_ = stack
    settings.agent_run_max_attempts = 6
    run, _ = service.create(MANAGER, _spec())
    worker = _worker(stack, crash_at="before_proposal_commit")
    with pytest.raises(WorkerCrashed):
        worker.run_available()
    assert store.get(run.run_id).status == RUNNING
    assert store.side_effect_count(run.run_id) == 0
    store.mark_lease_expired(run.run_id, datetime.now(UTC))
    worker.crash_at = None
    worker.run_available()
    waiting = store.get(run.run_id)
    assert waiting.status == "waiting_approval"
    service.approve(
        COMPLIANCE,
        run.run_id,
        expected_version=waiting.state_version,
        action_digest=waiting.action_digest,
        request_id=str(uuid4()),
    )
    worker.crash_at = "before_side_effect_commit"
    with pytest.raises(WorkerCrashed):
        worker.run_available()
    assert store.side_effect_count(run.run_id) == 0
    store.mark_lease_expired(run.run_id, datetime.now(UTC))
    worker.crash_at = "after_side_effect_commit"
    with pytest.raises(WorkerCrashed):
        worker.run_available()
    assert store.get(run.run_id).status == "succeeded"
    assert store.side_effect_count(run.run_id) == 1
    worker.crash_at = None
    worker.run_available()
    assert store.side_effect_count(run.run_id) == 1


def test_two_workers_fence_the_same_run(stack):
    service, store, settings, registry, flags = stack
    run, _ = service.create(MANAGER, _spec())
    now = datetime.now(UTC)
    barrier = threading.Barrier(2)
    claimed: list[AgentRun | None] = []

    def claim(worker_id: str) -> None:
        local = PostgresRunStore(psycopg_dsn(os.environ["TEST_POSTGRES_DSN"]))
        try:
            barrier.wait()
            claimed.append(local.claim(worker_id, 30, now))
        finally:
            local.close()

    threads = [threading.Thread(target=claim, args=(name,)) for name in ("worker-a", "worker-b")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    winners = [item for item in claimed if item is not None]
    assert len(winners) == 1
    winner = winners[0]
    store.mark_lease_expired(run.run_id, now)
    other = RunWorker(store, registry, flags, settings, worker_id="worker-c")
    stale = winner.snapshot()
    stale.status = "waiting_approval"
    from kp.runs.errors import LeaseLost, VersionConflict

    with pytest.raises((LeaseLost, VersionConflict)):
        store.save(
            stale,
            expected_version=winner.state_version,
            expected_status=RUNNING,
            require_lease=True,
            lease_token=winner.lease_token,
            now=now,
            event_type="run.waiting_approval",
            event_payload={},
            audit=None,
        )
    other.run_available()
    assert store.side_effect_count(run.run_id) == 0
    assert store.get(run.run_id).status == "waiting_approval"


def test_approval_while_the_worker_is_stopped_then_resumes_once(stack):
    service, store, *_ = stack
    run, _ = service.create(MANAGER, _spec())
    _worker(stack).run_available()
    waiting = store.get(run.run_id)
    approved = service.approve(
        COMPLIANCE,
        run.run_id,
        expected_version=waiting.state_version,
        action_digest=waiting.action_digest,
        request_id=str(uuid4()),
    )
    assert approved.status == "resuming"
    assert store.side_effect_count(run.run_id) == 0
    _worker(stack, worker_id="revived").run_available()
    assert store.get(run.run_id).status == "succeeded"
    assert store.side_effect_count(run.run_id) == 1


def test_duplicate_delivery_keeps_one_row_and_redis_is_unused(stack):
    service, store, *_ = stack
    run, _ = service.create(MANAGER, _spec())
    worker = _worker(stack)
    worker.run_available()
    waiting = store.get(run.run_id)
    service.approve(
        COMPLIANCE,
        run.run_id,
        expected_version=waiting.state_version,
        action_digest=waiting.action_digest,
        request_id=str(uuid4()),
    )
    first = RunWorker(store, service.registry, service.flags, service.settings, worker_id="one")
    second = RunWorker(store, service.registry, service.flags, service.settings, worker_id="two")
    first.run_available()
    second.run_available()
    assert store.get(run.run_id).status == "succeeded"
    assert store.side_effect_count(run.run_id) == 1


def test_deadline_fails_a_queued_run_without_a_side_effect(stack):
    service, store, settings, registry, flags = stack
    service._now_fn = lambda: datetime.now(UTC) - timedelta(seconds=settings.agent_run_deadline_seconds + 5)
    run, _ = service.create(MANAGER, _spec())
    # The deadline is computed from the service clock, which is already in the past relative to the worker.
    service._now_fn = None
    stored = store.get(run.run_id)
    assert stored.deadline_at <= datetime.now(UTC)
    RunWorker(store, registry, flags, settings, worker_id="deadline").run_available()
    assert store.get(run.run_id).status == FAILED
    assert store.get(run.run_id).error_code == "deadline"
    assert store.side_effect_count(run.run_id) == 0
