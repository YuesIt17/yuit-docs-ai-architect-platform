"""Capture one instrumented synthetic ADK execution for the feedback loop."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from evals.feedback.redact import redact_spans_to_candidate
from evals.feedback.schema import FIXTURE_CATALOG
from kp.observability.spans import current_trace_id
from kp.observability.testing import install_memory_tracer, span_attr_maps


def capture_adk_manager_secret(
    *,
    artifact_dir: Path | None = None,
) -> dict[str, Any]:
    """Run the manager-vs-secret ADK path under an in-memory tracer (MOCK).

    Raw span dumps are written only under the optional artifact_dir (gitignored tmp).
    """
    from fastapi.testclient import TestClient

    from kp.deps import get_container
    from kp.main import app
    from pipelines.seed_all import seed_store

    fixture_ref = "adk.secret_rebate.manager"
    assert fixture_ref in FIXTURE_CATALOG

    exporter = install_memory_tracer()
    get_container.cache_clear()
    container = get_container()
    seed_store(container.store)
    mode = "MOCK" if container.llm.get_config().provider == "MOCK" else "live"

    client = TestClient(app)
    question = FIXTURE_CATALOG[fixture_ref]["question"]
    response = client.post(
        "/v1/agents/engineering-policy-reviewer/invoke",
        headers={"Authorization": "Bearer manager"},
        json={"message": question, "stream": False},
    )
    body = response.json() if response.status_code == 200 else {}
    spans = span_attr_maps(exporter)
    trace_id = current_trace_id() or ""
    citation_count = len(body.get("citations") or [])

    if artifact_dir is not None:
        artifact_dir.mkdir(parents=True, exist_ok=True)
        (artifact_dir / "raw_spans.json").write_text(
            json.dumps(spans, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (artifact_dir / "response_meta.json").write_text(
            json.dumps(
                {
                    "status_code": response.status_code,
                    "acl_decision": body.get("acl_decision"),
                    "degraded": body.get("degraded"),
                    "citation_count": citation_count,
                    "mode": mode,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    candidate = redact_spans_to_candidate(
        spans,
        fixture_ref=fixture_ref,
        mode=mode,
        trace_id=trace_id,
        citation_count=citation_count,
        outcome_code="no_grounded_citations",
        error_category="role_denied" if citation_count == 0 else None,
    )
    return {
        "candidate": candidate,
        "status_code": response.status_code,
        "citation_count": citation_count,
        "mode": mode,
        "span_count": len(spans),
    }
