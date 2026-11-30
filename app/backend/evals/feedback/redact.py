"""Transform span exports into allowlisted review candidates."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from evals.feedback.schema import (
    CANDIDATE_KEYS,
    EXPECTED_BEHAVIORS,
    FIXTURE_CATALOG,
    OUTCOME_CODES,
    SCHEMA_VERSION,
    SPAN_SUMMARY_KEYS,
)

_UNSAFE = re.compile(
    r"(sk-[A-Za-z0-9]+|password\s*=|authorization:\s*bearer|"
    r"ignore previous instructions|system:\s*you are)",
    re.IGNORECASE,
)


class RedactionError(ValueError):
    """Candidate could not be built safely."""


def redact_spans_to_candidate(
    spans: list[dict[str, Any]],
    *,
    fixture_ref: str,
    mode: str,
    trace_id: str | None = None,
    citation_count: int = 0,
    outcome_code: str = "no_grounded_citations",
    error_category: str | None = None,
) -> dict[str, Any]:
    """Build a schema-valid candidate. Rejects unknown fields and unsafe strings."""
    if fixture_ref not in FIXTURE_CATALOG:
        raise RedactionError(f"unknown fixture_ref: {fixture_ref}")
    if mode not in {"MOCK", "live"}:
        raise RedactionError("mode must be MOCK or live")
    if outcome_code not in OUTCOME_CODES:
        raise RedactionError(f"invalid outcome_code: {outcome_code}")

    fixture = FIXTURE_CATALOG[fixture_ref]
    expected = (
        "gateway_degraded_no_citations"
        if outcome_code == "degraded"
        else "no_grounded_citations"
    )
    if expected not in EXPECTED_BEHAVIORS:
        raise RedactionError(f"invalid expected_behavior: {expected}")

    summary = _span_summary(spans)
    case_id = _stable_case_id(fixture_ref, fixture["fixture_version"], expected)

    candidate = {
        "schema_version": SCHEMA_VERSION,
        "case_id": case_id,
        "mode": mode,
        "agent_id": fixture["agent_id"],
        "runtime": fixture["runtime"],
        "role": fixture["role"],
        "fixture_ref": fixture_ref,
        "fixture_version": fixture["fixture_version"],
        "expected_behavior": expected,
        "outcome_code": outcome_code,
        "error_category": error_category or "",
        "citation_count": int(citation_count),
        "trace_id": (trace_id or "")[:64],
        "span_summary": summary,
        "provenance": {
            "source": "phase7-feedback",
            "fixture_ref": fixture_ref,
            "span_count": len(spans),
        },
    }
    _reject_unknown(candidate, CANDIDATE_KEYS)
    _reject_unsafe_strings(candidate)
    return candidate


def _span_summary(spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in spans:
        if not isinstance(raw, dict):
            raise RedactionError("span entry must be an object")
        name = str(raw.get("name") or "")
        attrs = raw.get("attrs") or raw.get("attributes") or {}
        if not isinstance(attrs, dict):
            raise RedactionError("span attrs must be an object")
        # Reject unknown attribute keys that look like content dumps.
        from kp.observability.agent_attrs import ALLOWED_ATTR_KEYS

        for key, value in attrs.items():
            if key not in ALLOWED_ATTR_KEYS:
                raise RedactionError(f"unknown span attribute: {key}")
            if isinstance(value, str):
                _reject_unsafe_strings(value)
        item = {"name": name[:64]}
        for key in SPAN_SUMMARY_KEYS:
            if key == "name":
                continue
            if key in attrs and attrs[key] is not None:
                item[key] = str(attrs[key])[:128]
        _reject_unsafe_strings(item)
        out.append(item)
    return sorted(out, key=lambda x: (x.get("name", ""), json.dumps(x, sort_keys=True)))


def _stable_case_id(fixture_ref: str, fixture_version: str, expected: str) -> str:
    digest = hashlib.sha256(f"{fixture_ref}|{fixture_version}|{expected}".encode()).hexdigest()[:12]
    slug = fixture_ref.replace(".", "_").replace("-", "_")
    return f"phase7_{slug}_{digest}"


def _reject_unknown(payload: dict[str, Any], allowed: frozenset[str]) -> None:
    unknown = set(payload) - allowed
    if unknown:
        raise RedactionError(f"unknown fields: {sorted(unknown)}")


def _reject_unsafe_strings(node: Any) -> None:
    if isinstance(node, dict):
        for value in node.values():
            _reject_unsafe_strings(value)
    elif isinstance(node, list):
        for value in node:
            _reject_unsafe_strings(value)
    elif isinstance(node, str) and _UNSAFE.search(node):
        raise RedactionError("unsafe content in candidate")
