# Phase 11 verification — 2026-12-01

Branch `feat/phase11-proactive-review`, stacked on Phase 10. Decision: [ADR-019](../../architecture/adr/ADR-019-readonly-supplier-review.md).

Windows 10.0.26200. Backend tests used `app/backend/.venv` (Python 3.14.6). CI remains Python 3.12. No cloud API key. Docker was still down, so this slice uses the in-memory bus and the in-memory run ledger. A live Kafka trigger was not built.

The model label on this path is **MOCK**. No live model was called.

## What ran

`tests/test_phase11_trigger.py` (7 passed, 1.29s). Full backend suite after this slice: **278 passed / 12 skipped** (51.70s). Ruff: all checks passed. Python 3.12 was not run locally.

| Check | Result |
| --- | --- |
| HTTP create of `supplier_policy_change_review` returns 422 | PASS |
| HTTP create of `record_demo_policy_acknowledgement` still returns 202 | PASS |
| Direct `RunService.create` without the trigger identity raises `UnsupportedAction` | PASS |
| No run before the consumer watermark | PASS |
| One run after drain, service principal `svc-adk-reviewer`, role `category_manager` | PASS |
| A `role: guest` field on the event is ignored | PASS |
| Duplicate `consider` returns the same `run_id` | PASS |
| A new trigger object on the same ledger returns that row (replay) | PASS |
| Succeeded run has `evaluation_mode` MOCK and zero side effects | PASS |
| Outbox length is unchanged by execution (no follow-up event) | PASS |
| Stale version, revoked document, compliance-only ACL, and `causal_depth` 1 on the event do not start a run | PASS |
| Concurrency cap 1 raises `ReviewCapped` for a second open review | PASS |
| Kill switch at execution fails the run with `kill_switch` and zero side effects | PASS |
| Kill switch at enqueue raises `AgentKillSwitchError` | PASS |
| Attempt cap 1 with a failing gateway probe ends `retry_exhausted` | PASS |
| Token budget 0 at execution ends `budget` | PASS |
| Causal depth 2 at execution ends `loop_limit` | PASS |
| A deadline already past ends `deadline` | PASS |
| Revoke after enqueue fails execution with `revoked` | PASS |
| Acknowledgement side-effect check constraint text is unchanged | PASS |
| `evals.feedback_cli promote` writes a MOCK case only under `tmp/phase11-feedback/` | PASS |

The scratch case does not contain the fixture sentence or a bearer token. `evals/golden.jsonl` was not the promote target.

Create audit row uses `user_id` `svc-adk-reviewer`. `correlation_id` is the event id.

## Not run

| Item | Status |
| --- | --- |
| Live Kafka trigger | BLOCKED. Broker was not verified (`docker info` failed in the Phase 9 run; not retried as healthy). |
| Postgres `agent_run_triggers` apply | BLOCKED locally (`TEST_POSTGRES_DSN` unset). Migration `002_agent_run_triggers.sql` is applied by `PostgresRunStore._migrate` when that store starts. CI has Postgres. This machine did not see CI. |
| Live model tool-calling | NOT_VERIFIED. Outcome is MOCK. |
| Python 3.12 | NOT_VERIFIED locally |

`record_demo_policy_acknowledgement` still requires a different compliance officer. This slice does not insert `agent_run_side_effects` for the new action.
