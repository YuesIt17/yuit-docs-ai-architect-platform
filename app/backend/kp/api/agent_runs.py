"""HTTP API for durable agent runs. This router does not serve ingestion jobs."""

from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from kp.agents.registry import AgentRegistryError
from kp.api.agent_errors import http_from_registry
from kp.api.deps import container_dep, principal_dep
from kp.deps import AppContainer
from kp.runs.errors import RunError
from kp.runs.models import TERMINAL, AgentRun, RunCreate, public_outcome, public_proposal
from kp.runs.service import RunService
from kp.security.rbac import Principal

router = APIRouter(tags=["agent-runs"])

_KEY = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
_CORRELATION = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class AgentRunCreateBody(BaseModel):
    agent_id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$", max_length=64)
    action_kind: str = Field(pattern=r"^[a-z][a-z0-9_-]*$", max_length=64)
    policy_query: str = Field(min_length=1, max_length=500)
    session_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class AgentRunDecision(BaseModel):
    expected_version: int = Field(ge=1)
    action_digest: str = Field(min_length=8, max_length=80)


class AgentRunReject(AgentRunDecision):
    reason_code: str = Field(pattern=r"^[a-z_]{1,64}$")


class AgentRunCancel(BaseModel):
    expected_version: int = Field(ge=1)
    action_digest: str | None = Field(default=None, max_length=80)


class AgentRunView(BaseModel):
    run_id: str
    status: str
    state_version: int
    agent_id: str
    manifest_version: str
    runtime: str
    action_kind: str
    action_digest: str | None
    initiator_user_id: str
    initiator_role: str
    session_id: str | None
    correlation_id: str
    policy_query: str
    proposal: dict[str, Any] | None
    decision: str | None
    error_code: str | None
    outcome: dict[str, Any] | None
    attempt_count: int
    approval_expires_at: str | None
    created_at: str
    updated_at: str


def _view(run: AgentRun) -> AgentRunView:
    return AgentRunView(
        run_id=run.run_id,
        status=run.status,
        state_version=run.state_version,
        agent_id=run.agent_id,
        manifest_version=run.manifest_version,
        runtime=run.runtime,
        action_kind=run.action_kind,
        action_digest=run.action_digest,
        initiator_user_id=run.initiator_user_id,
        initiator_role=run.initiator_role,
        session_id=run.session_id,
        correlation_id=run.correlation_id,
        policy_query=run.policy_query,
        proposal=public_proposal(run.proposal),
        decision=run.decision,
        error_code=run.error_code,
        outcome=public_outcome(run.outcome),
        attempt_count=run.attempt_count,
        approval_expires_at=None if run.approval_expires_at is None else run.approval_expires_at.isoformat(),
        created_at=run.created_at.isoformat(),
        updated_at=run.updated_at.isoformat(),
    )


def _raise(exc: Exception) -> None:
    if isinstance(exc, RunError):
        raise HTTPException(status_code=exc.http_status, detail=exc.code) from exc
    if isinstance(exc, AgentRegistryError):
        raise http_from_registry(exc) from exc
    raise HTTPException(status_code=500, detail="agent_run_error") from exc


def _service(c: AppContainer) -> RunService:
    return c.run_service


def _correlation(value: str | None, fallback: str) -> str:
    if value and _CORRELATION.fullmatch(value):
        return value
    return fallback


def _mirror(
    c: AppContainer,
    principal: Principal,
    run: AgentRun | None,
    decision: str,
    request_id: str,
    agent_id: str,
) -> None:
    c.store.audit.append(
        {
            "request_id": request_id,
            "trace_id": None,
            "user_id": principal.user_id,
            "role": principal.role,
            "modality": "agent_run",
            "agent_id": run.agent_id if run is not None else agent_id,
            "team_id": c.settings.llm_team_id,
            "gateway": c.settings.llm_gateway,
            "model_route": None,
            "prompt_version": c.settings.prompt_version,
            "flag_variant": None,
            "flag_provider": None,
            "agent_version": None if run is None else run.manifest_version,
            "runtime": None if run is None else run.runtime,
            "policy_reason": None,
            "model_uri": None,
            "index_version": c.settings.index_version,
            "policy_version": c.settings.policy_version,
            "tokens_in": 0,
            "tokens_out": 0,
            "tokens_estimated": False,
            "cost_est": 0,
            "acl_decision": decision,
            "degraded": False,
            "latency_ms": 0,
        }
    )


@router.post("/v1/agent-runs")
def create_agent_run(
    body: AgentRunCreateBody,
    idempotency_key: Annotated[str, Header()],
    c: AppContainer = Depends(container_dep),
    principal: Principal = Depends(principal_dep),
    x_request_id: Annotated[str | None, Header()] = None,
):
    """Create a run or return the existing one for this caller and idempotency key."""
    if not _KEY.fullmatch(idempotency_key):
        raise HTTPException(status_code=422, detail="idempotency_key_invalid")
    request_id = str(uuid4())
    spec = RunCreate(
        agent_id=body.agent_id,
        action_kind=body.action_kind,
        policy_query=body.policy_query.strip(),
        session_id=body.session_id,
        idempotency_key=idempotency_key,
        correlation_id=_correlation(x_request_id, request_id),
        request_id=request_id,
    )
    try:
        run, created = _service(c).create(principal, spec)
    except Exception as exc:
        _mirror(c, principal, None, "deny", request_id, body.agent_id)
        _raise(exc)
    _mirror(c, principal, run, "allow", request_id, run.agent_id)
    return JSONResponse(status_code=202 if created else 200, content=_view(run).model_dump())


@router.get("/v1/agent-runs/{run_id}", response_model=AgentRunView)
def get_agent_run(
    run_id: str,
    c: AppContainer = Depends(container_dep),
    principal: Principal = Depends(principal_dep),
):
    try:
        return _view(_service(c).get(principal, run_id))
    except Exception as exc:
        _raise(exc)


@router.post("/v1/agent-runs/{run_id}/approve", response_model=AgentRunView)
def approve_agent_run(
    run_id: str,
    body: AgentRunDecision,
    c: AppContainer = Depends(container_dep),
    principal: Principal = Depends(principal_dep),
):
    request_id = str(uuid4())
    try:
        run = _service(c).approve(
            principal,
            run_id,
            expected_version=body.expected_version,
            action_digest=body.action_digest,
            request_id=request_id,
        )
    except Exception as exc:
        _raise(exc)
    _mirror(c, principal, run, "allow", request_id, run.agent_id)
    return _view(run)


@router.post("/v1/agent-runs/{run_id}/reject", response_model=AgentRunView)
def reject_agent_run(
    run_id: str,
    body: AgentRunReject,
    c: AppContainer = Depends(container_dep),
    principal: Principal = Depends(principal_dep),
):
    request_id = str(uuid4())
    try:
        run = _service(c).reject(
            principal,
            run_id,
            expected_version=body.expected_version,
            action_digest=body.action_digest,
            reason_code=body.reason_code,
            request_id=request_id,
        )
    except Exception as exc:
        _raise(exc)
    _mirror(c, principal, run, "deny", request_id, run.agent_id)
    return _view(run)


@router.post("/v1/agent-runs/{run_id}/cancel", response_model=AgentRunView)
def cancel_agent_run(
    run_id: str,
    body: AgentRunCancel,
    c: AppContainer = Depends(container_dep),
    principal: Principal = Depends(principal_dep),
):
    request_id = str(uuid4())
    try:
        run = _service(c).cancel(
            principal,
            run_id,
            expected_version=body.expected_version,
            action_digest=body.action_digest,
            request_id=request_id,
        )
    except Exception as exc:
        _raise(exc)
    _mirror(c, principal, run, "deny", request_id, run.agent_id)
    return _view(run)


@router.get("/v1/agent-runs/{run_id}/events")
async def agent_run_events(
    run_id: str,
    follow: bool = Query(default=False),
    follow_seconds: float = Query(default=0.0, ge=0.0, le=30.0),
    c: AppContainer = Depends(container_dep),
    principal: Principal = Depends(principal_dep),
    last_event_id: Annotated[str | None, Header()] = None,
):
    """Replay persisted events. `follow` polls until the run is terminal or the cap elapses."""
    try:
        _service(c).get(principal, run_id)
    except Exception as exc:
        _raise(exc)
    after = _parse_last_event_id(last_event_id)
    heartbeat = max(0.05, float(c.settings.agent_run_sse_heartbeat_seconds))

    async def generate():
        cursor = after
        for event in c.run_service.store.events(run_id, cursor):
            cursor = event.seq
            yield _format_sse(event)
        yield ": heartbeat\n\n"
        if not follow:
            return
        deadline = time.monotonic() + follow_seconds
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            await asyncio.sleep(min(heartbeat, max(0.0, remaining)))
            current = c.run_service.store.get(run_id)
            for event in c.run_service.store.events(run_id, cursor):
                cursor = event.seq
                yield _format_sse(event)
            yield ": heartbeat\n\n"
            if current is not None and current.status in TERMINAL:
                return

    return StreamingResponse(generate(), media_type="text/event-stream")


def _parse_last_event_id(value: str | None) -> int:
    if value is None or value == "":
        return 0
    if not value.isdigit():
        raise HTTPException(status_code=422, detail="invalid_last_event_id")
    return int(value)


def _format_sse(event) -> str:
    payload = {"seq": event.seq, "type": event.event_type, "run_id": event.run_id, **event.payload}
    data = json.dumps(payload, separators=(",", ":"), default=str)
    return f"id: {event.seq}\nevent: {event.event_type}\ndata: {data}\n\n"
