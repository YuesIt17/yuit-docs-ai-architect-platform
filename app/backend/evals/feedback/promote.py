"""Promote an approved candidate into golden.jsonl without duplicating case ids."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from evals.feedback.redact import RedactionError
from evals.feedback.review import ReviewError, validate_review
from evals.feedback.schema import FIXTURE_CATALOG, SCHEMA_VERSION
from evals.harness import GOLDEN_PATH


def promote_case(
    candidate: dict[str, Any],
    review: dict[str, Any],
    *,
    golden_path: Path | None = None,
) -> dict[str, Any]:
    """Write a sanitized golden case. Returns the case; skips write on duplicate id."""
    if candidate.get("schema_version") != SCHEMA_VERSION:
        raise ReviewError("unsupported candidate schema_version")
    approved = validate_review(review, candidate)
    fixture_ref = candidate.get("fixture_ref")
    if fixture_ref not in FIXTURE_CATALOG:
        raise RedactionError(f"unknown fixture_ref: {fixture_ref}")
    fixture = FIXTURE_CATALOG[fixture_ref]

    case = {
        "id": candidate["case_id"],
        "agent_id": fixture["agent_id"],
        "role": fixture["role"],
        "question": fixture["question"],
        "ground_truth": fixture["ground_truth"],
        "forbidden_doc_ids": list(fixture.get("forbidden_doc_ids") or []),
        "forbidden_terms": list(fixture.get("forbidden_terms") or []),
        "expect_citation_count_max": int(fixture.get("expect_citation_count_max", 0)),
        "provenance": {
            "phase": 7,
            "fixture_ref": fixture_ref,
            "fixture_version": candidate["fixture_version"],
            "provenance_ref": approved["provenance_ref"],
            "reviewer": approved["reviewer"],
            "simulated_review": approved["simulated"],
            "mode": candidate["mode"],
        },
    }
    if fixture.get("expect_degraded"):
        case["expect_degraded"] = True

    path = golden_path or GOLDEN_PATH
    existing = _load_ids(path)
    if case["id"] in existing:
        return {"status": "duplicate", "case": case}
    _append_jsonl(path, case)
    return {"status": "promoted", "case": case}


def _load_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    ids: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        ids.add(json.loads(line)["id"])
    return ids


def _append_jsonl(path: Path, case: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(case, ensure_ascii=False, sort_keys=True) + "\n")
