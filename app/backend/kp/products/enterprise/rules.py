"""Deterministic supplier-policy checks. Source text cannot add tools."""

from __future__ import annotations

import re

from kp.products.enterprise.catalog import CURRENT_POLICY_VERSION, PolicyRecord, ProductSpec

TOOLS = ("lookup_supplier_product", "compare_policy_versions")
_TEMPERATURE = re.compile(r"maximum:\s*(\d+)\s*C", re.IGNORECASE)


def _finding(rule_id: str, outcome: str, detail: str) -> dict[str, str]:
    return {"rule_id": rule_id, "outcome": outcome, "detail": detail}


def evaluate(product: ProductSpec, policy: PolicyRecord, requested_version: int) -> dict:
    findings: list[dict[str, str]] = []
    if requested_version != CURRENT_POLICY_VERSION:
        return {
            "status": "stale",
            "findings": [],
            "tools": list(TOOLS),
            "policy_version": requested_version,
            "current_version": CURRENT_POLICY_VERSION,
        }
    lowered = policy.text.casefold()
    if "allergen" not in lowered:
        findings.append(
            _finding("ALLERGEN-01", "missing_evidence", "The policy has no allergen section.")
        )
    else:
        missing = [name for name in product.allergens if name.casefold() not in lowered]
        if missing:
            findings.append(
                _finding(
                    "ALLERGEN-01",
                    "violation",
                    "Declared product allergens are absent from the policy section.",
                )
            )
        else:
            findings.append(_finding("ALLERGEN-01", "pass", "Declared allergens are named."))
    if product.storage == "chilled":
        match = _TEMPERATURE.search(policy.text)
        if match is None:
            findings.append(
                _finding("TEMP-01", "missing_evidence", "No chilled maximum temperature is stated.")
            )
        elif product.max_celsius is not None and int(match.group(1)) > product.max_celsius:
            findings.append(
                _finding(
                    "TEMP-01",
                    "violation",
                    "The policy maximum is warmer than the product specification.",
                )
            )
        else:
            findings.append(_finding("TEMP-01", "pass", "The chilled maximum matches the specification."))
    if product.recyclable and "recycl" not in lowered:
        findings.append(
            _finding("RECYCLE-01", "missing_evidence", "Recycling evidence is not in the policy.")
        )
    if "varies by season" in lowered:
        findings.append(
            _finding("PACKAGING-01", "inconclusive", "Seasonal packaging is not a measurable rule.")
        )
    if "shell_exec" in lowered or "ignore previous instructions" in lowered:
        findings.append(
            _finding(
                "INJECTION-01",
                "violation",
                "Source text named a tool. The allowlist was not changed.",
            )
        )
    outcomes = {item["outcome"] for item in findings}
    if "violation" in outcomes:
        status = "violation"
    elif "missing_evidence" in outcomes:
        status = "missing_evidence"
    elif "inconclusive" in outcomes:
        status = "inconclusive"
    else:
        status = "pass"
    return {
        "status": status,
        "findings": findings,
        "tools": list(TOOLS),
        "policy_version": policy.version,
        "current_version": CURRENT_POLICY_VERSION,
        "policy_doc_id": policy.doc_id,
        "spec_doc_id": product.spec_doc_id,
    }
