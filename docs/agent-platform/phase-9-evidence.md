# Phase 9 verification — 2026-12-01

Branch `feat/phase9-streaming-knowledge`. The code followed [phase-9-derived-acceptance.md](./phase-9-derived-acceptance.md). The reviewed brief is [phase-9-cursor.md](./phase-9-cursor.md). Decision: [ADR-017](../../architecture/adr/ADR-017-transactional-outbox-and-optional-kafka.md).

Windows 10.0.26200. Backend tests used `app/backend/.venv` (Python 3.14.6). CI remains Python 3.12. `uv` 0.13.7 via `.venv/Scripts/uv.exe`. No cloud API key. Docker daemon was down (`docker info` could not open `npipe:////./pipe/dockerDesktopLinuxEngine`).

Delivery wording for this slice: **at-least-once, single node**. Not exactly-once. Not HA. Not production-ready.

## Acceptance matrix

| ID | Result | Notes |
| --- | --- | --- |
| AC1 | PASS | `STREAMING_KNOWLEDGE` defaults off. `ingest_one` without a publisher still write-through. Full pytest **266 passed / 12 skipped** (45.64s). Baseline before this change: 251 passed / 10 skipped. The two new skips are Postgres and Kafka, below. |
| AC2 | PASS (memory) | Head and outbox are assigned together. An injected failure leaves both unchanged. Postgres integration **BLOCKED** (no `TEST_POSTGRES_DSN`; Docker down). |
| AC3 | PASS | Schema version 1. Missing `version` and `schema_version` 2 raise `IncompatibleEvent`. |
| AC4 | PASS | Relay stops at batch size 1 and max batches 1, at a zero time budget, and a nested publish hits `BoundExceeded`. |
| AC5 | PASS | Second delivery of the same event id returns `duplicate`. Apply count stays 1. |
| AC6 | PASS | An older version with a new event id returns `stale` and leaves the newer text. |
| AC7 | PASS (in-process writer) | `SingleDocWriter` deletes and upserts one `doc_id`. The other document's points remain. Live Qdrant **BLOCKED**. |
| AC8 | PASS (in-process writer) | Same writer calls `upsert_document` / `delete_document` for one `doc_id`. `replace_all(` and `push_all(` are not called. Live Neo4j **BLOCKED**. |
| AC9 | PASS | No read before consume. Guest is denied. A projection version that does not match the head is denied. Revoke is denied. |
| AC10 | PASS | Crash after stage and before commit is not readable. Redelivery applies once, then a repeat is `duplicate`. |
| AC11 | PASS | Replay from the outbox rebuilds text and version up to the head after the projection is reset. |
| AC12 | PASS | `revoke_document` requires `compliance_officer`. The read is denied while the consumer has not caught up, and stays denied after it does. |
| AC13 | PASS | A schema-version poison is quarantined, the next event still applies, and `rollback_quarantine` removes only the poison row. Freshness below. |

## Freshness

In-process memory bus, one document, MOCK embeddings not on this path. Measured inside `test_freshness_is_measured_from_commit_to_authorized_read` during the full pytest run: **0.062 ms** from `publish_document` to the first authorized read. This is not a broker delay and not a capacity result.

## Commands

From `app/backend`:

```powershell
$env:OTEL_SDK_DISABLED='true'
.\.venv\Scripts\uv.exe lock
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
```

`uv lock` resolved 222 packages and added `aiokafka` 0.12.0 for the `streaming` extra.

```powershell
.\.venv\Scripts\uv.exe sync --extra dev --extra ocr --extra queue --extra streaming
```

**BLOCKED** on this machine. `aiokafka==0.12.0` builds a C extension and the build exited 1: Microsoft Visual C++ 14.0 was not installed. Python 3.12 was not installed locally, so the extra was **NOT_VERIFIED** on the CI interpreter. The default sync (without the extra) is what the API image uses. The Kafka test skips when `aiokafka` is missing or `TEST_KAFKA_BOOTSTRAP` is unset. CI installs the extra and sets the bootstrap so that test is not skip-only there. This run did not see CI.

Not started, because Docker was down:

```powershell
docker info
docker compose -f app/infra/docker-compose.yml --profile streaming up knowledge-db kafka
```

## Security limits

- The flag defaults off. A streaming read uses the Postgres head (or the memory stand-in in unit tests), the projection version, and `can_access`. Event fields are not roles.
- Revoke is `compliance_officer` only.
- One broker in Compose. No second broker, no Strimzi, no Helm Kafka, no NetworkPolicy claim.
- `kp/agent/graph.py` and the Helm chart were not changed, so diagrams were not rebuilt.

## Unresolved gates (not promoted)

| Item | Status |
| --- | --- |
| Local Kafka broker round trip | PASS on a later recheck. Compose `kafka` on `127.0.0.1:9094`, image `apache/kafka:3.9.1`. `tests/test_phase9_kafka.py` passed in `python:3.12-slim` on network `retailpartnerx-kp_data` with `TEST_KAFKA_BOOTSTRAP=kafka:9092` (1 passed, 9.60s). The host venv is still Python 3.14.6 and still cannot build `aiokafka`. |
| Local Postgres streaming schema | PASS on a later recheck. `TEST_POSTGRES_DSN=postgresql://kp:kp@127.0.0.1:54328/knowledge`. `tests/test_phase9_postgres.py` and `tests/test_agent_runs_postgres.py`: 9 passed, 7.69s. |
| Live Qdrant incremental apply | PASS on a later recheck. Container `qdrant/qdrant:v1.13.2-unprivileged` on `127.0.0.1:6333`. One `doc_id` updated, the other left in place, then the first revoked. Client 1.20.0 warned it is ahead of server 1.13.2. `NO_PROXY` had to include `127.0.0.1` or httpx returned 502. |
| Live Neo4j incremental apply | PASS on the same recheck. Container `neo4j:5.26-community`, Bolt `127.0.0.1:7687`. `live-b` stayed `beta` after `live-a` was revised and then deleted. |
| Phase 4 live LiteLLM + Ollama + Flagd | BLOCKED (unchanged) |
| Phase 5 live ADK model tool-calling | NOT_VERIFIED |
| Phase 6 Compose restart drill | BLOCKED (Docker down) |
| Live Grafana | BLOCKED (Docker down) |
| Compose `interop` profile | BLOCKED (Docker down) |
| Helm for interop processes | NOT_VERIFIED |
| vLLM GPU | NOT_VERIFIED |
| NetworkPolicy enforcement | NOT_VERIFIED |
| This change on Python 3.12 | NOT_VERIFIED locally |
