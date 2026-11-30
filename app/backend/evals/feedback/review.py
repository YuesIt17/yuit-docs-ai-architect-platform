"""Explicit human review gate before golden promotion."""

from __future__ import annotations

from typing import Any

from evals.feedback.schema import DECISIONS, EXPECTED_BEHAVIORS, REVIEW_KEYS, SCHEMA_VERSION


class ReviewError(ValueError):
    """Review record is invalid or not approved."""


def validate_review(review: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    """Validate a review decision against a candidate. Does not promote."""
    if not isinstance(review, dict):
        raise ReviewError("review must be an object")
    unknown = set(review) - REVIEW_KEYS
    if unknown:
        raise ReviewError(f"unknown review fields: {sorted(unknown)}")
    if review.get("schema_version") != SCHEMA_VERSION:
        raise ReviewError("unsupported review schema_version")
    decision = review.get("decision")
    if decision not in DECISIONS:
        raise ReviewError("decision must be approve or reject")
    if not review.get("reviewer"):
        raise ReviewError("reviewer is required")
    if review.get("case_id") != candidate.get("case_id"):
        raise ReviewError("review case_id does not match candidate")
    if review.get("fixture_version") != candidate.get("fixture_version"):
        raise ReviewError("fixture_version mismatch")
    expected = review.get("expected_behavior")
    if expected not in EXPECTED_BEHAVIORS:
        raise ReviewError("invalid expected_behavior")
    if expected != candidate.get("expected_behavior"):
        raise ReviewError("expected_behavior mismatch")
    if not review.get("provenance_ref"):
        raise ReviewError("provenance_ref is required")
    # Never treat model output as truth: reviews must not carry answer/ground_truth overrides.
    if "ground_truth" in review or "answer" in review:
        raise ReviewError("review must not set ground_truth or answer")
    if decision != "approve":
        raise ReviewError("candidate was not approved")
    return {
        "schema_version": SCHEMA_VERSION,
        "decision": decision,
        "reviewer": str(review["reviewer"])[:128],
        "case_id": candidate["case_id"],
        "fixture_version": candidate["fixture_version"],
        "expected_behavior": expected,
        "provenance_ref": str(review["provenance_ref"])[:256],
        "notes": str(review.get("notes") or "")[:512],
        "simulated": bool(review.get("simulated", False)),
    }
