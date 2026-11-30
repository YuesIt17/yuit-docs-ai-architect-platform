# Phase 7 verification — 2026-11-30

Branch `feat/phase7-eval-feedback-loop` (from `origin/main` at `ff224a8`). Windows 10.0.26200, Docker engine 29.9.2 available. Hardware: Intel Core i7-8550U, ~32 GiB RAM. Backend tests used `app/backend/.venv` (Python 3.14.6). No cloud API key was used. Ollama/vLLM were not started for judge scores.

OpenSpec-compatible change notes: [`openspec/changes/phase-7-eval-feedback/`](../../openspec/changes/phase-7-eval-feedback/).

## Acceptance matrix

| ID | Result | Notes |
| --- | --- | --- |
| AC01 | PASS (MOCK) | GraphRAG + ADK MOCK + ledger tests remain green after instrumentation. Final: **231 passed / 14 skipped**; ruff clean. Baseline before change: 217 passed / 14 skipped. |
| AC02 | PASS (MOCK) | `tests/test_phase7_telemetry.py` — success, denied tool, gateway degraded, worker retry; canaries absent. |
| AC03 | PASS (MOCK) | `evals.feedback_cli capture` → schema-valid candidate; negatives in `tests/test_phase7_feedback.py`. |
| AC04 | PASS | Explicit review promoted `phase7_adk_secret_rebate_manager_aac6d56b9334`; duplicate promote returns `duplicate`. |
| AC05 | PASS (MOCK) | Baseline `evals.run_eval` exit 0; deliberate `expect_degraded` regression exit 1; restore exit 0. Reports under `tmp/phase7-eval*.json` (not committed). |
| AC06 | PASS (config) / BLOCKED (live UI) | Dashboard JSON `agent-platform-ops` provisioned; SLI + runbook docs. Grafana `http://127.0.0.1:3000` timed out — live render **BLOCKED**. MOCK gateway-retry drill in telemetry tests. |
| AC07 | PASS | ACL gates unchanged in CI (`quality.yml` has no `--judge`); `test_judge_cannot_override_acl_failures`. |
| AC08 | PASS (docs) | [audit-design.md](./audit-design.md), [operational-visibility.md](./operational-visibility.md), [measurement-procedure.md](./measurement-procedure.md). No unsupported certification claims. |
| AC09 | PASS | README / roadmap / capabilities / evaluation / docs index / defense deck updated. Diagrams sources unchanged — not rebuilt. |

## Commands

From `app/backend`:

```powershell
$env:OTEL_SDK_DISABLED='true'
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evals.run_eval --report ..\..\tmp\phase7-eval.json
.\.venv\Scripts\python.exe -m evals.feedback_cli capture --out ..\..\tmp\phase7-feedback
.\.venv\Scripts\python.exe -m evals.feedback_cli promote --candidate ..\..\tmp\phase7-feedback\candidate.json --review ..\..\tmp\phase7-feedback\review.json --golden evals\golden.jsonl
```

## Unresolved gates (not promoted)

| Item | Status |
| --- | --- |
| Phase 4 live LiteLLM + Ollama + Flagd smoke | BLOCKED (prior evidence 2026-11-29) |
| Phase 5 live ADK model tool-calling | not verified |
| Phase 6 Compose restart drill | incomplete |
| Real DeepEval / local judge scores | NOT_VERIFIED |
| Live Grafana Agent Platform Ops render | BLOCKED this run |

## Security limits

Allowlisted span attributes only; raw traces stay in `tmp/`. Promotion rejects unknown fields, unsafe strings, and unapproved reviews. Worker spans correlate by `run_id` without claiming W3C parent continuation across the ledger.
