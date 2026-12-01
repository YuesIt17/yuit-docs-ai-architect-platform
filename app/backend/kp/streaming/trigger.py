"""Read-only review after a supplier-policy change. The broker is not required."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import datetime

from kp.interop import SERVICE_ADK
from kp.runs.models import (
    SUPPLIER_REVIEW_ACTION,
    SUPPLIER_REVIEW_DEPTH,
    SUPPLIER_REVIEW_QUERY,
    SUPPLIER_REVIEW_ROLE,
    SUPPLIER_REVIEW_RULE,
    SUPPLIER_REVIEWER_AGENT_ID,
    AgentRun,
    RunCreate,
)
from kp.runs.service import RunService
from kp.runs.worker import RunWorker
from kp.security.rbac import Principal
from kp.streaming.events import SUPPLIER_CHANGED, ReviewDeferred, validate_event
from kp.streaming.fence import authorize_streaming_read
from kp.streaming.pipeline import KnowledgeStream


class ReviewCapped(Exception):
    """The open read-only review cap is already full."""

    code = "review_capped"


def trigger_idempotency_key(
    event_id: str,
    rule_version: str,
    agent_id: str,
    document_version: int,
) -> str:
    raw = f"{event_id}|{rule_version}|{agent_id}|{int(document_version)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def wire_kafka_review(stream: KnowledgeStream, run_service: RunService) -> PolicyChangeTrigger:
    """Attach the Phase 11 trigger to the consumer used by a Kafka drain.

    The in-memory tests call `consider` themselves. This wiring runs only when
    the streaming worker is started with a bootstrap server.
    """
    trigger = PolicyChangeTrigger(stream, run_service)

    def callback(event: dict) -> None:
        try:
            trigger.consider(event)
        except ReviewCapped as exc:
            raise ReviewDeferred() from exc

    stream.consumer.set_review_callback(callback)
    return trigger


class PolicyChangeTrigger:
    """Create one ledger run when the watermark has the published version.

    The caller is always the interop service principal. A role on the event is ignored.
    This object does not publish another knowledge event.
    """

    def __init__(self, stream: KnowledgeStream, runs: RunService):
        self.stream = stream
        self.runs = runs
        self.follow_ups = 0

    def consider(self, event: dict) -> AgentRun | None:
        if event.get("event_type") != SUPPLIER_CHANGED:
            return None
        if int(event.get("causal_depth") or 0) != 0:
            return None
        checked = validate_event(event)
        doc_id = checked["doc_id"]
        version = int(checked["version"])
        principal = Principal(SERVICE_ADK, SUPPLIER_REVIEW_ROLE)
        head = self.stream.store.get_head(doc_id)
        if not authorize_streaming_read(
            head,
            self.stream.projection.committed_version(doc_id),
            principal,
        ):
            return None
        if head is None or int(head.version) != version:
            return None
        link = self.stream.store.supplier_link(checked["supplier_id"])
        if (
            link is None
            or link.get("status") != "published"
            or int(link["policy_version"]) != version
        ):
            return None
        existing_id = self.runs.store.get_trigger(
            checked["event_id"],
            SUPPLIER_REVIEW_RULE,
            SUPPLIER_REVIEWER_AGENT_ID,
            version,
        )
        if existing_id is not None:
            return self.runs.store.get(existing_id)
        if self.runs.store.open_action_count(SUPPLIER_REVIEW_ACTION) >= int(
            self.runs.settings.supplier_review_max_concurrency
        ):
            raise ReviewCapped()
        trigger = {
            "event_id": checked["event_id"],
            "rule_version": SUPPLIER_REVIEW_RULE,
            "agent_id": SUPPLIER_REVIEWER_AGENT_ID,
            "document_version": version,
            "doc_id": doc_id,
            "supplier_id": checked["supplier_id"],
            "causal_depth": SUPPLIER_REVIEW_DEPTH,
            "token_budget": int(self.runs.settings.supplier_review_token_budget),
        }
        spec = RunCreate(
            agent_id=SUPPLIER_REVIEWER_AGENT_ID,
            action_kind=SUPPLIER_REVIEW_ACTION,
            policy_query=SUPPLIER_REVIEW_QUERY,
            session_id=None,
            idempotency_key=trigger_idempotency_key(
                checked["event_id"],
                SUPPLIER_REVIEW_RULE,
                SUPPLIER_REVIEWER_AGENT_ID,
                version,
            ),
            correlation_id=checked["event_id"],
            request_id=checked["event_id"],
        )
        run, _created = self.runs.create(principal, spec, trigger=trigger)
        return run

    def execute(
        self,
        *,
        now_fn: Callable[[], datetime] | None = None,
        probe: Callable[[], str] | None = None,
    ) -> int:
        worker = RunWorker(
            self.runs.store,
            self.runs.registry,
            self.runs.flags,
            self.runs.settings,
            worker_id=SERVICE_ADK,
            now_fn=now_fn,
            probe=probe,
        )
        worker.readonly_recheck = self.recheck
        return worker.run_available()

    def recheck(self, run: AgentRun) -> str:
        """Permission and version check at execution. Event roles are not an input."""
        if run.initiator_user_id != SERVICE_ADK or run.initiator_role != SUPPLIER_REVIEW_ROLE:
            return "denied"
        proposal = run.proposal or {}
        if proposal.get("service_id") != SERVICE_ADK:
            return "denied"
        doc_id = str(proposal.get("doc_id") or "")
        version = proposal.get("document_version")
        if not doc_id or version is None:
            return "denied"
        head = self.stream.store.get_head(doc_id)
        principal = Principal(SERVICE_ADK, SUPPLIER_REVIEW_ROLE)
        if head is not None and head.status == "revoked":
            return "revoked"
        if head is None or int(head.version) != int(version):
            return "stale"
        if not authorize_streaming_read(
            head,
            self.stream.projection.committed_version(doc_id),
            principal,
        ):
            return "denied"
        supplier_id = proposal.get("supplier_id")
        if supplier_id:
            link = self.stream.store.supplier_link(str(supplier_id))
            if link is not None and link.get("status") == "revoked":
                return "revoked"
            if link is None or int(link["policy_version"]) != int(version):
                return "stale"
        return "allow"
