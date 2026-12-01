"""Versioned knowledge events. A breaking payload is rejected, not applied."""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

SCHEMA_VERSION = 1
UPSERTED = "document.upserted"
REVOKED = "document.revoked"
SUPPLIER_CHANGED = "supplier_policy.changed"

_UPSERT_FIELDS = (
    "event_id",
    "event_type",
    "schema_version",
    "doc_id",
    "version",
    "classification",
    "allowed_roles",
    "content_hash",
    "status",
    "title",
    "corpus",
    "text",
)
_REVOKE_FIELDS = ("event_id", "event_type", "schema_version", "doc_id", "version", "status")
_SUPPLIER_FIELDS = (
    "event_id",
    "event_type",
    "schema_version",
    "doc_id",
    "version",
    "policy_version",
    "supplier_id",
    "classification",
    "allowed_roles",
    "content_hash",
    "status",
    "title",
    "corpus",
    "text",
)
_REQUIRED = {
    UPSERTED: _UPSERT_FIELDS,
    REVOKED: _REVOKE_FIELDS,
    SUPPLIER_CHANGED: _SUPPLIER_FIELDS,
}


class IncompatibleEvent(ValueError):
    """The payload is not compatible with the schema this process understands."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


class ReviewDeferred(RuntimeError):
    """The read-only review could not be opened. The projection offset stays uncommitted."""


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def new_event_id() -> str:
    return str(uuid.uuid4())


def build_upserted(
    *,
    doc_id: str,
    version: int,
    classification: str,
    allowed_roles: list[str],
    text: str,
    title: str,
    corpus: str,
    event_id: str | None = None,
    entities: list[dict[str, str]] | None = None,
    topics: list[str] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "event_id": event_id or new_event_id(),
        "event_type": UPSERTED,
        "schema_version": SCHEMA_VERSION,
        "doc_id": doc_id,
        "version": version,
        "classification": classification,
        "allowed_roles": list(allowed_roles),
        "content_hash": content_hash(text),
        "status": "published",
        "title": title,
        "corpus": corpus,
        "text": text,
    }
    if entities:
        payload["entities"] = entities
    if topics:
        payload["topics"] = topics
    return payload


def build_revoked(*, doc_id: str, version: int, event_id: str | None = None) -> dict[str, Any]:
    return {
        "event_id": event_id or new_event_id(),
        "event_type": REVOKED,
        "schema_version": SCHEMA_VERSION,
        "doc_id": doc_id,
        "version": version,
        "status": "revoked",
    }


def build_supplier_changed(
    *,
    doc_id: str,
    version: int,
    supplier_id: str,
    classification: str,
    allowed_roles: list[str],
    text: str,
    title: str,
    corpus: str,
    event_id: str | None = None,
) -> dict[str, Any]:
    """One logical change. The same transaction is the only publisher."""
    return {
        "event_id": event_id or new_event_id(),
        "event_type": SUPPLIER_CHANGED,
        "schema_version": SCHEMA_VERSION,
        "doc_id": doc_id,
        "version": version,
        "policy_version": version,
        "supplier_id": supplier_id,
        "classification": classification,
        "allowed_roles": list(allowed_roles),
        "content_hash": content_hash(text),
        "status": "published",
        "title": title,
        "corpus": corpus,
        "text": text,
        "causal_depth": 0,
    }


def validate_event(payload: Any) -> dict[str, Any]:
    """Return a copy of a compatible event, or raise IncompatibleEvent."""
    if not isinstance(payload, dict):
        raise IncompatibleEvent("payload")
    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise IncompatibleEvent("schema_version")
    event_type = payload.get("event_type")
    required = _REQUIRED.get(event_type)
    if required is None:
        raise IncompatibleEvent("event_type")
    for field in required:
        if field not in payload:
            raise IncompatibleEvent(field)
    event_id = payload.get("event_id")
    doc_id = payload.get("doc_id")
    if not isinstance(event_id, str) or not event_id:
        raise IncompatibleEvent("event_id")
    if not isinstance(doc_id, str) or not doc_id:
        raise IncompatibleEvent("doc_id")
    version = payload.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise IncompatibleEvent("version")
    status = payload.get("status")
    if event_type == REVOKED:
        if status != "revoked":
            raise IncompatibleEvent("status")
        return {key: payload[key] for key in required}
    if not isinstance(payload.get("classification"), str) or not payload["classification"]:
        raise IncompatibleEvent("classification")
    roles = payload.get("allowed_roles")
    if not isinstance(roles, list) or not roles or not all(isinstance(role, str) and role for role in roles):
        raise IncompatibleEvent("allowed_roles")
    if not isinstance(payload.get("content_hash"), str) or not payload["content_hash"]:
        raise IncompatibleEvent("content_hash")
    if not isinstance(payload.get("text"), str):
        raise IncompatibleEvent("text")
    if status != "published":
        raise IncompatibleEvent("status")
    if event_type == SUPPLIER_CHANGED:
        if payload.get("policy_version") != version:
            raise IncompatibleEvent("policy_version")
        if not isinstance(payload.get("supplier_id"), str) or not payload["supplier_id"]:
            raise IncompatibleEvent("supplier_id")
    normalized = dict(payload)
    normalized["allowed_roles"] = list(roles)
    normalized["schema_version"] = SCHEMA_VERSION
    return normalized
