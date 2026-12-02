---
name: test-and-regression
description: >-
  Designs failure and regression tests for Coraium and runs the allowlisted
  test command. Use when adding tests, reproducing a bug, or checking that a
  fix did not drop an ACL or idempotency case.
---

# Test and regression

Read [permissions.md](../../../docs/agent-platform/engineering/harness/permissions.md) for the allowlist. Do not start Docker to make a skip disappear.

## Procedure

1. Find the existing test module before writing a new one.
2. Assert the failure mode: denial, stale version, duplicate, timeout, or illegal transition.
3. Keep mocks labeled. A memory bus result is not a Kafka result.
4. Run the smallest command that covers the change. Then say what was not run.
5. If the assertion fails, fix the product behavior or the test. Do not delete the assertion to go green.

## Anchors

- ACL: `app/backend/tests/test_acl.py`
- GraphRAG: `app/backend/tests/test_graphrag.py`
- Runs: `app/backend/tests/test_agent_runs.py` when that file is present, plus phase 6–7 tests
- Streaming: `app/backend/tests/test_phase9_streaming.py`
- BFF: `app/bff/internal/server/server_test.go`, `internal/session/store_test.go`

If a listed file is absent, say so and search `tests/` again.

## Verify

Record the working directory, the command, and the pass or fail counts.

## Stop

No production data. No weakening of an ACL assertion. No `--no-verify`.

## Example

`/test-and-regression` after a relay change. Run the streaming test module. Do not treat a skipped Postgres test as a pass.
