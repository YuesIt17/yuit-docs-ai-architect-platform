"""Allowlisted attributes for agent/tool/run telemetry (Phase 7).

Identifiers may appear on spans. Metric labels must stay bounded enums.
Never emit prompts, documents, tokens/credentials, approval payloads, PII,
or unrestricted exception text.
"""

from __future__ import annotations

from typing import Any

ALLOWED_ATTR_KEYS = frozenset(
    {
        "request_id",
        "run_id",
        "session_id",
        "agent_id",
        "runtime",
        "manifest_version",
        "gateway_alias",
        "outcome",
        "error_category",
        "tool_name",
        "tool_outcome",
        "retry_count",
        "approval_status",
        "attempt",
        "event_type",
        "mode",
        "role",
        "model_uri",
        # Phase 8. Identifiers may ride on spans. They are not metric labels.
        "protocol",
        "operation",
        "service_id",
        "task_id",
        "duration_ms",
    }
)

PROTOCOLS = frozenset({"local", "mcp", "a2a"})
OPERATIONS = frozenset(
    {
        "initialize",
        "list_tools",
        "call_tool",
        "discover_card",
        "send_task",
        "get_task",
        "cancel_task",
        "lookup",
    }
)
SERVICE_IDS = frozenset(
    {
        "svc-kp-api",
        "svc-mcp-knowledge",
        "svc-adk-reviewer",
        "svc-langgraph-retail",
    }
)

OUTCOMES = frozenset(
    {
        "success",
        "degraded",
        "denied",
        "failed",
        "cancelled",
        "retry",
        "waiting_approval",
    }
)

ERROR_CATEGORIES = frozenset(
    {
        "gateway_unavailable",
        "policy_denied",
        "tool_denied",
        "role_denied",
        "timeout",
        "kill_switch",
        "lease_lost",
        "retry_exhausted",
        "deadline",
        "stale_digest",
        "admission_rejected",
        "unknown",
        "remote_unavailable",
        "unsupported_tenant",
        "replay",
        "malformed",
    }
)

TOOL_OUTCOMES = frozenset({"success", "denied", "error", "withheld"})

APPROVAL_STATUSES = frozenset(
    {
        "none",
        "waiting",
        "approved",
        "denied",
        "expired",
    }
)

# Substrings that must never appear in attribute *values* we set from untrusted input.
_SENSITIVE_MARKERS = (
    "sk-",
    "password",
    "authorization:",
    "bearer ",
    "api_key",
    "-----begin",
    "ignore previous instructions",
    "canary-secret-rebate-991",
    "canary-token-do-not-log",
)


class TelemetryAttributeError(ValueError):
    """Raised when a caller tries to set a disallowed telemetry attribute."""


def sanitize_attrs(attrs: dict[str, Any]) -> dict[str, Any]:
    """Return only allowlisted keys with bounded enum values where applicable.

    Unknown keys raise. None values are dropped. Strings are length-capped.
    """
    out: dict[str, Any] = {}
    for key, value in attrs.items():
        if key not in ALLOWED_ATTR_KEYS:
            raise TelemetryAttributeError(f"disallowed telemetry attribute: {key}")
        if value is None:
            continue
        if key == "outcome" and str(value) not in OUTCOMES:
            raise TelemetryAttributeError(f"invalid outcome: {value}")
        if key == "error_category" and str(value) not in ERROR_CATEGORIES:
            raise TelemetryAttributeError(f"invalid error_category: {value}")
        if key == "tool_outcome" and str(value) not in TOOL_OUTCOMES:
            raise TelemetryAttributeError(f"invalid tool_outcome: {value}")
        if key == "approval_status" and str(value) not in APPROVAL_STATUSES:
            raise TelemetryAttributeError(f"invalid approval_status: {value}")
        if key == "protocol" and str(value) not in PROTOCOLS:
            raise TelemetryAttributeError(f"invalid protocol: {value}")
        if key == "operation" and str(value) not in OPERATIONS:
            raise TelemetryAttributeError(f"invalid operation: {value}")
        if key == "service_id" and str(value) not in SERVICE_IDS:
            raise TelemetryAttributeError(f"invalid service_id: {value}")
        if isinstance(value, str):
            lowered = value.casefold()
            if any(marker in lowered for marker in _SENSITIVE_MARKERS):
                raise TelemetryAttributeError(f"sensitive marker in attribute {key}")
            out[key] = value[:128]
        elif isinstance(value, bool | int):
            out[key] = value
        else:
            out[key] = str(value)[:128]
    return out


def apply_span_attributes(span: Any, attrs: dict[str, Any]) -> None:
    """Set allowlisted attributes on an OTel span object."""
    for key, value in sanitize_attrs(attrs).items():
        try:
            span.set_attribute(key, value)
        except Exception:
            continue


def classify_chat_outcome(state: dict[str, Any]) -> tuple[str, str | None]:
    """Map a chat/runtime state dict to (outcome, error_category|None)."""
    if state.get("degraded"):
        return "degraded", "gateway_unavailable"
    decision = str(state.get("acl_decision") or "")
    if decision.startswith("deny"):
        if "policy" in decision:
            return "denied", "policy_denied"
        if "runtime" in decision:
            return "denied", "admission_rejected"
        if "retrieval" in decision:
            return "denied", "role_denied"
        return "denied", "unknown"
    if decision == "degraded_model":
        return "degraded", "gateway_unavailable"
    return "success", None
