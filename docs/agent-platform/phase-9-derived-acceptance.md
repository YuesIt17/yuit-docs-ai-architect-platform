# Phase 9 cursor — derived acceptance spec

This file records the 13 acceptance criteria the 2026-12-01 implementation followed. It was written because, at the time, [roadmap.md](./roadmap.md) stopped at Phase 8. The reviewed brief later landed on `main` as [phase-9-cursor.md](./phase-9-cursor.md). The two lists are not the same. Evidence for what was run is in [phase-9-evidence.md](./phase-9-evidence.md).

Parent branch at derivation: `feat/phase8-interoperability` at `df34a91`. No Phase 9 code existed.

## Baseline recorded before implementation

Commands ran from `app/backend` unless noted. Windows 10.0.26200. Interpreter: `app/backend/.venv` **Python 3.14.6**. CI remains Python 3.12 via `uv.lock`. `uv` 0.13.7 was `app/backend/.venv/Scripts/uv.exe` (not on `PATH`). `OTEL_SDK_DISABLED=true`.

| Command | Result |
| --- | --- |
| `uv lock --check` | PASS (exit 0, resolved 221 packages) |
| `uv sync --extra dev --extra ocr --extra queue` | PASS (exit 0) |
| `python -m ruff check .` | PASS (exit 0) |
| `python -m pytest -q` | PASS: **251 passed, 10 skipped**, 52.69s |
| `python -m evals.run_eval --report tmp/m0-eval-report.json` | PASS (exit 0): 16 cases, `failures: []`, `acl_leaks` 0, `retrieval_recall` 1.0 |
| repo root `pytest -q tests/architecture` with `PYTHONPATH=tools/diagrams;app/backend` | PASS: **69 passed**, 8.51s |
| `docker info` | **BLOCKED**. The client could not open `npipe:////./pipe/dockerDesktopLinuxEngine`. |

The raw log is `tmp/m0-baseline.log` (gitignored). Outstanding live gates were **not** promoted. Docker was down, so these commands were not started:

| Gate | Status | Command not started |
| --- | --- | --- |
| Phase 4 live LiteLLM + Ollama + Flagd | BLOCKED | `docker compose -f app/infra/docker-compose.yml --profile gateway --profile llm --profile flags up` |
| Phase 5 live ADK model tool-calling | NOT_VERIFIED | no live model was started |
| Phase 6 Compose restart drill | BLOCKED | `docker compose -f app/infra/docker-compose.phase6.yml up` |
| Live Grafana Agent Platform Ops | BLOCKED | `docker compose -f app/infra/docker-compose.yml --profile obs up` |
| Compose `interop` profile | BLOCKED | `docker compose -f app/infra/docker-compose.yml --profile interop up` |
| Helm for interop processes | NOT_VERIFIED | Helm chart was not changed or installed |
| vLLM GPU runtime | NOT_VERIFIED | no NVIDIA runtime was started |
| NetworkPolicy enforcement | NOT_VERIFIED | Docker Desktop CNI is not treated as enforcement proof |
| This tree on Python 3.12 | NOT_VERIFIED | local venv is 3.14.6; the lockfile is what CI installs |

## Decisions this spec assumes

- `STREAMING_KNOWLEDGE` defaults off. Ingest and vision keep today's write-through.
- One Postgres transaction writes the authoritative document head and the outbox row. No Debezium beside that publisher.
- Kafka is an optional single-node KRaft Compose profile. No Strimzi, no Helm Kafka, no second broker.
- The consumer updates one `doc_id` at a time. It does not call `replace_all` or `push_all(clear=True)`.
- A streaming read is returned only when the projection version equals the Postgres head, the head is `published`, and `can_access` passes. Event-supplied roles are not trusted.
- Wording for delivery: at-least-once, single node. Not exactly-once. Not HA. Not production-ready.

## Acceptance

Each row is recorded again in [phase-9-evidence.md](./phase-9-evidence.md) after the tests for that row are run.

1. Profile off: existing ingest and retrieval tests still pass.
2. Head and outbox commit or roll back together.
3. Events carry a schema version; a compatibility test rejects a breaking payload.
4. Relay and consumer are bounded (batch, time, concurrency).
5. Duplicate delivery does not double-apply.
6. An older version does not overwrite a newer projection.
7. Qdrant update is incremental for one `doc_id`.
8. Neo4j update is incremental for one `doc_id`.
9. Stale projection or revoked/unauthorized ACL is not retrievable.
10. Crash between consume and projection commit redelivers once and stays idempotent; a partial projection is not authorized.
11. Replay from the outbox rebuilds the projection up to the recorded head.
12. Revoke committed while the consumer is stopped is denied on read, then the projection catches up after restart.
13. Poison events quarantine without blocking the partition; rollback steps are tested. Freshness is the measured delay from head commit to first authorized read. Wording: at-least-once, single node, not exactly-once, not HA.
