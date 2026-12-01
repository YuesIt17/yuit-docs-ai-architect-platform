"""Product journeys. They reuse admission and the run ledger."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from kp.agents.registry import AgentRegistryError
from kp.api.agent_errors import http_from_registry
from kp.api.deps import container_dep, principal_dep
from kp.deps import AppContainer
from kp.products.engineering.files import SecretDenied, TraversalDenied
from kp.products.engineering.workspace import EngineeringWorkspace, execute_patch
from kp.products.enterprise.workspace import EnterpriseWorkspace
from kp.products.errors import AccessDenied, IsolationNotProven, NotApproved, UnsupportedTenant
from kp.products.personal.logic import health_evidence, journey
from kp.products.personal.profiles import PROFILE_STORE
from kp.runs.errors import RunError
from kp.security.rbac import Principal

router = APIRouter(prefix="/v1/products", tags=["products"])


class EnterpriseReportBody(BaseModel):
    supplier_id: str = Field(min_length=3, max_length=64)
    sku: str = Field(min_length=3, max_length=64)
    policy_version: int = Field(ge=1, le=100)
    idempotency_key: str = Field(pattern=r"^[A-Za-z0-9_-]{8,128}$")
    tenant_id: str | None = None


class PathBody(BaseModel):
    path: str = Field(min_length=1, max_length=200)
    tenant_id: str | None = None


class PatchBody(BaseModel):
    idempotency_key: str = Field(pattern=r"^[A-Za-z0-9_-]{8,128}$")
    tenant_id: str | None = None


class JourneyBody(BaseModel):
    profile_id: str = Field(pattern=r"^[a-z0-9-]{3,64}$")
    tenant_id: str | None = None


class HealthBody(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    tenant_id: str | None = None


class ProfileBody(BaseModel):
    profile_id: str = Field(pattern=r"^[a-z0-9-]{3,64}$")
    consent: bool
    ttl_seconds: int = Field(ge=1, le=86400)
    note: str = Field(default="", max_length=200)


def _raise_product(exc: Exception) -> None:
    if isinstance(exc, AgentRegistryError):
        raise http_from_registry(exc) from exc
    if isinstance(exc, RunError):
        raise HTTPException(status_code=exc.http_status, detail=exc.code) from exc
    if isinstance(exc, (AccessDenied, SecretDenied, TraversalDenied)):
        raise HTTPException(status_code=403, detail=getattr(exc, "code", "denied")) from exc
    if isinstance(exc, UnsupportedTenant):
        raise HTTPException(status_code=422, detail=exc.code) from exc
    if isinstance(exc, NotApproved):
        raise HTTPException(status_code=409, detail=exc.code) from exc
    if isinstance(exc, IsolationNotProven):
        raise HTTPException(status_code=501, detail=exc.code) from exc
    if isinstance(exc, FileNotFoundError):
        raise HTTPException(status_code=404, detail="not_found") from exc
    raise exc


@router.post("/enterprise/reports")
def enterprise_report(
    body: EnterpriseReportBody,
    principal: Principal = Depends(principal_dep),
    c: AppContainer = Depends(container_dep),
):
    try:
        return EnterpriseWorkspace(c.run_service).report(
            principal,
            supplier_id=body.supplier_id,
            sku=body.sku,
            policy_version=body.policy_version,
            idempotency_key=body.idempotency_key,
            request_id=body.idempotency_key,
            tenant_id=body.tenant_id,
        )
    except Exception as exc:
        _raise_product(exc)


@router.get("/enterprise/documents/{doc_id}")
def enterprise_document(
    doc_id: str,
    principal: Principal = Depends(principal_dep),
    c: AppContainer = Depends(container_dep),
):
    try:
        text = EnterpriseWorkspace(c.run_service).read_document(principal, doc_id)
    except Exception as exc:
        _raise_product(exc)
    if text is None:
        raise HTTPException(status_code=404, detail="not_found")
    return {"doc_id": doc_id, "text": text}


@router.post("/engineering/context")
def engineering_context(
    body: PathBody,
    principal: Principal = Depends(principal_dep),
    c: AppContainer = Depends(container_dep),
):
    try:
        return EngineeringWorkspace(c.run_service).context(
            principal, body.path, tenant_id=body.tenant_id
        )
    except Exception as exc:
        _raise_product(exc)


@router.post("/engineering/specs")
def engineering_spec(
    principal: Principal = Depends(principal_dep),
    c: AppContainer = Depends(container_dep),
):
    try:
        return EngineeringWorkspace(c.run_service).draft_spec(principal)
    except Exception as exc:
        _raise_product(exc)


@router.post("/engineering/patches")
def engineering_patch(
    body: PatchBody,
    principal: Principal = Depends(principal_dep),
    c: AppContainer = Depends(container_dep),
):
    try:
        proposal = EngineeringWorkspace(c.run_service).propose_patch(
            principal,
            idempotency_key=body.idempotency_key,
            request_id=body.idempotency_key,
            tenant_id=body.tenant_id,
        )
        proposal["execution"] = "NOT_IMPLEMENTED"
        return proposal
    except Exception as exc:
        _raise_product(exc)


@router.post("/engineering/patches/execute")
def engineering_execute(principal: Principal = Depends(principal_dep)):
    _ = principal
    try:
        execute_patch("")
    except Exception as exc:
        _raise_product(exc)


@router.post("/personal/journey")
def personal_journey(
    body: JourneyBody,
    principal: Principal = Depends(principal_dep),
):
    try:
        return journey(principal, body.profile_id, tenant_id=body.tenant_id)
    except Exception as exc:
        _raise_product(exc)


@router.post("/personal/health")
def personal_health(
    body: HealthBody,
    principal: Principal = Depends(principal_dep),
):
    if principal.role != "store_associate":
        raise HTTPException(status_code=403, detail="denied")
    try:
        if body.tenant_id:
            from kp.products.errors import reject_tenant

            reject_tenant(body.tenant_id)
        return health_evidence(body.message)
    except Exception as exc:
        _raise_product(exc)


@router.post("/personal/profiles")
def save_profile(
    body: ProfileBody,
    principal: Principal = Depends(principal_dep),
):
    try:
        PROFILE_STORE.save(
            principal,
            body.profile_id,
            {"note": body.note},
            consent=body.consent,
            ttl_seconds=body.ttl_seconds,
            now=datetime.now(UTC),
        )
    except Exception as exc:
        _raise_product(exc)
    return {"saved": True, "profile_id": body.profile_id}


@router.get("/personal/profiles/{profile_id}")
def export_profile(
    profile_id: str,
    principal: Principal = Depends(principal_dep),
):
    try:
        body = PROFILE_STORE.export(principal, profile_id, datetime.now(UTC))
    except Exception as exc:
        _raise_product(exc)
    if body is None:
        raise HTTPException(status_code=404, detail="not_found")
    return body


@router.delete("/personal/profiles/{profile_id}")
def delete_profile(
    profile_id: str,
    principal: Principal = Depends(principal_dep),
):
    try:
        deleted = PROFILE_STORE.delete(principal, profile_id)
    except Exception as exc:
        _raise_product(exc)
    return {"deleted": deleted}
