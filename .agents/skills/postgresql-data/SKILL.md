---
name: postgresql-data
description: >-
  Works with the Coraium PostgreSQL run ledger and streaming schema, including
  leases and down migrations. Use when editing kp/runs, streaming SQL, or a
  migration. Do not apply a migration to a live database.
paths:
  - "app/backend/kp/runs/**/*.py"
  - "app/backend/kp/runs/migrations/**"
  - "app/backend/kp/streaming/migrations/**"
---

# PostgreSQL

Run ledger schema: `app/backend/kp/runs/migrations/001_agent_runs.sql`. Down script sits beside it. Streaming schema: `kp/streaming/migrations/001_streaming_knowledge.sql`.

`RunStore` selection is `kp/runs/factory.py` (`memory` or `postgres`). Claim and compare-and-swap live in `kp/runs/postgres.py` (`claim`, lease columns, `_check_cas`).

Legal status edges are `TRANSITIONS` in `kp/runs/models.py`. `assert_transition` raises `IllegalTransition`.

Postgres integration in Phase 9 was BLOCKED when Docker and `TEST_POSTGRES_DSN` were absent. Later notes may record a recheck. Read the evidence file before saying a migration ran.

## Stop

No `DROP` against a shared database. No hand-edited success row. Human approval before applying SQL outside tests.
