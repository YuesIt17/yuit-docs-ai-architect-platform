"""Run ledger records and the allowed state machine. See ADR-015."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from kp.runs.errors import IllegalTransition

QUEUED = "queued"
RUNNING = "running"
WAITING_APPROVAL = "waiting_approval"
RESUMING = "resuming"
SUCCEEDED = "succeeded"
FAILED = "failed"
CANCELLED = "cancelled"

STATUSES = frozenset(
    {QUEUED, RUNNING, WAITING_APPROVAL, RESUMING, SUCCEEDED, FAILED, CANCELLED}
)
TERMINAL = frozenset({SUCCEEDED, FAILED, CANCELLED})

# Claim of an expired running/resuming lease keeps the status and only replaces the lease.
TRANSITIONS = frozenset(
    {
        (QUEUED, RUNNING),
        (QUEUED, CANCELLED),
        (QUEUED, FAILED),
        (RUNNING, WAITING_APPROVAL),
        (RUNNING, FAILED),
        (RUNNING, CANCELLED),
        (WAITING_APPROVAL, RESUMING),
        (WAITING_APPROVAL, CANCELLED),
        (RESUMING, SUCCEEDED),
        (RESUMING, FAILED),
        (RESUMING, CANCELLED),
        # Read-only supplier review finishes from RUNNING and does not wait for approval.
        (RUNNING, SUCCEEDED),
    }
)

ACTION_KIND = "record_demo_policy_acknowledgement"
REVIEWER_AGENT_ID = "engineering-policy-reviewer"
APPROVER_ROLE = "compliance_officer"
# Read-only supplier review. It never inserts agent_run_side_effects.
SUPPLIER_REVIEW_ACTION = "supplier_policy_change_review"
SUPPLIER_REVIEWER_AGENT_ID = "supplier-policy-evidence-reviewer"
# Manifest required role for the service principal. Event payloads do not choose this.
SUPPLIER_REVIEW_ROLE = "category_manager"
SUPPLIER_REVIEW_RULE = "supplier-policy-change-review@1"
SUPPLIER_REVIEW_QUERY = "Review the published supplier policy version."
SUPPLIER_REVIEW_DEPTH = 1
ENTERPRISE_REPORT_ACTION = "enterprise_evidence_report"
ENTERPRISE_AGENT_ID = "enterprise-evidence-reviewer"
PATCH_ACTION = "propose_synthetic_patch"
SDLC_AGENT_ID = "engineering-sdlc-reviewer"
REJECT_REASONS = frozenset({"not_approved", "out_of_scope", "insufficient_evidence"})

_DOC_KEYS = ("doc_id", "chunk_id", "title", "classification", "rule")
_OUTCOME_KEYS = (
    "error_code",
    "side_effect_key",
    "evidence_source",
    "evidence_grounded",
    "gateway_status",
)


def can_transition(current: str, new: str) -> bool:
    """Return whether `current -> new` is a legal persisted change."""
    return (current, new) in TRANSITIONS


def assert_transition(current: str, new: str) -> None:
    if not can_transition(current, new):
        raise IllegalTransition()


def canonical_digest(payload: dict[str, Any]) -> str:
    """Stable sha256 over canonical JSON. Fixture text and gateway text are not inputs."""
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def request_digest(
    *,
    agent_id: str,
    action_kind: str,
    policy_query: str,
    session_id: str | None,
) -> str:
    return canonical_digest(
        {
            "action_kind": action_kind,
            "agent_id": agent_id,
            "policy_query": policy_query,
            "session_id": session_id or "",
        }
    )


def input_digest(*, action_kind: str, policy_query: str) -> str:
    return canonical_digest({"action_kind": action_kind, "policy_query": policy_query})


def action_digest_for(
    *,
    action_kind: str,
    agent_id: str,
    manifest_version: str,
    initiator_user_id: str,
    doc_ids: list[str],
    query_digest: str,
) -> str:
    return canonical_digest(
        {
            "action_kind": action_kind,
            "agent_id": agent_id,
            "manifest_version": manifest_version,
            "initiator_user_id": initiator_user_id,
            "doc_ids": list(doc_ids),
            "input_digest": query_digest,
        }
    )


@dataclass
class AgentRun:
    """One platform-owned run. Runtime checkpoints are not stored here."""

    run_id: str
    status: str
    state_version: int
    idempotency_principal: str
    idempotency_key: str
    request_digest: str
    agent_id: str
    manifest_version: str
    runtime: str
    entrypoint: str
    action_kind: str
    initiator_user_id: str
    initiator_role: str
    input_digest: str
    policy_query: str
    correlation_id: str
    request_id: str
    attempt_count: int
    max_attempts: int
    deadline_at: datetime
    created_at: datetime
    updated_at: datetime
    action_digest: str | None = None
    proposal: dict[str, Any] | None = None
    session_id: str | None = None
    lease_owner: str | None = None
    lease_token: str | None = None
    lease_expires_at: datetime | None = None
    approval_expires_at: datetime | None = None
    approved_by_user_id: str | None = None
    approved_by_role: str | None = None
    decision: str | None = None
    cancel_reason: str | None = None
    error_code: str | None = None
    outcome: dict[str, Any] | None = None

    def snapshot(self) -> AgentRun:
        return replace(
            self,
            proposal=copy.deepcopy(self.proposal),
            outcome=copy.deepcopy(self.outcome),
        )


@dataclass(frozen=True)
class RunEvent:
    run_id: str
    seq: int
    event_type: str
    payload: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True)
class RunCreate:
    agent_id: str
    action_kind: str
    policy_query: str
    session_id: str | None
    idempotency_key: str
    correlation_id: str
    request_id: str


def public_proposal(proposal: dict[str, Any] | None) -> dict[str, Any] | None:
    """Drop fixture body text. Model output is never part of this object."""
    if not proposal:
        return None
    documents = []
    for item in proposal.get("documents") or []:
        if not isinstance(item, dict):
            continue
        documents.append({key: item.get(key) for key in _DOC_KEYS})
    return {
        "evaluation_mode": proposal.get("evaluation_mode"),
        "evidence_source": proposal.get("evidence_source"),
        "evidence_grounded": False,
        "untrusted": True,
        "note": proposal.get("note"),
        "documents": documents,
        "withheld": int(proposal.get("withheld") or 0),
        "doc_ids": [str(item) for item in (proposal.get("doc_ids") or [])],
        "gateway_status": proposal.get("gateway_status") or "not_called",
    }


def public_outcome(outcome: dict[str, Any] | None) -> dict[str, Any] | None:
    if not outcome:
        return None
    visible = {key: outcome.get(key) for key in _OUTCOME_KEYS if key in outcome}
    if "evidence_grounded" in visible:
        visible["evidence_grounded"] = False
    return visible


def can_read(role: str, user_id: str, run: AgentRun) -> bool:
    """Owners and compliance officers can read. Other callers are told nothing."""
    if role == APPROVER_ROLE:
        return True
    return user_id == run.initiator_user_id
