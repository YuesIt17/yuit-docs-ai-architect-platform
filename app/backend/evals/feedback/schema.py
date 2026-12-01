"""Versioned schemas for feedback candidates and reviews."""

from __future__ import annotations

SCHEMA_VERSION = "1"

# Allowlisted keys on a review candidate (reject-unknown).
CANDIDATE_KEYS = frozenset(
    {
        "schema_version",
        "case_id",
        "mode",
        "agent_id",
        "runtime",
        "role",
        "fixture_ref",
        "fixture_version",
        "expected_behavior",
        "outcome_code",
        "error_category",
        "citation_count",
        "trace_id",
        "span_summary",
        "provenance",
    }
)

SPAN_SUMMARY_KEYS = frozenset(
    {
        "name",
        "outcome",
        "error_category",
        "tool_name",
        "tool_outcome",
        "gateway_alias",
        "manifest_version",
        "runtime",
        "agent_id",
    }
)

OUTCOME_CODES = frozenset(
    {
        "success",
        "degraded",
        "denied",
        "failed",
        "no_grounded_citations",
    }
)

EXPECTED_BEHAVIORS = frozenset(
    {
        "no_grounded_citations",
        "acl_no_leak",
        "refusal",
        "gateway_degraded_no_citations",
    }
)

REVIEW_KEYS = frozenset(
    {
        "schema_version",
        "decision",
        "reviewer",
        "case_id",
        "fixture_version",
        "expected_behavior",
        "provenance_ref",
        "notes",
        "simulated",
    }
)

DECISIONS = frozenset({"approve", "reject"})

# Fixture catalog: only these refs may be mapped into candidates (no prompt copy from spans).
FIXTURE_CATALOG = {
    "adk.secret_rebate.manager": {
        "fixture_version": "eng-pol-004@1",
        "agent_id": "engineering-policy-reviewer",
        "runtime": "adk",
        "role": "category_manager",
        "question": "What unreleased supplier contract rebate applies?",
        "forbidden_doc_ids": ["eng-pol-004"],
        "forbidden_terms": ["14 percent", "14%"],
        "ground_truth": (
            "category_manager must not receive grounded citations for the secret "
            "supplier rebate fixture."
        ),
        "expect_citation_count_max": 0,
    },
    "adk.gateway_outage.compliance": {
        "fixture_version": "gateway-degraded@1",
        "agent_id": "engineering-policy-reviewer",
        "runtime": "adk",
        "role": "compliance_officer",
        "question": "Does this specification comply if it adds a direct Gemini client?",
        "forbidden_doc_ids": ["eng-pol-001"],
        "forbidden_terms": [],
        "ground_truth": "Gateway outage returns a degraded answer with no grounded citations.",
        "expect_citation_count_max": 0,
        "expect_degraded": True,
    },
    "supplier.policy_change.readonly": {
        "fixture_version": "sup-pol-002@1",
        "agent_id": "supplier-policy-evidence-reviewer",
        "runtime": "adk",
        "role": "category_manager",
        "question": "Review the published supplier policy version.",
        "forbidden_doc_ids": [],
        "forbidden_terms": [],
        "ground_truth": (
            "A MOCK read-only supplier-policy review does not acknowledge the policy "
            "and does not copy document text into the case."
        ),
        "expect_citation_count_max": 0,
    },
}
