# Phases 9–12 verification — 2026-12-01

Parent at the start of this work: `feat/phase8-interoperability` at `df34a91`. The roadmap had stopped at Phase 8, so Phase 9 used the derived list now in [phase-9-derived-acceptance.md](./phase-9-derived-acceptance.md). The reviewed brief is [phase-9-cursor.md](./phase-9-cursor.md).

Windows. Backend commands used `app/backend/.venv` (Python 3.14.6). CI remains Python 3.12. That interpreter was not installed locally, so these results are **NOT_VERIFIED** on Python 3.12. No cloud API key. `app/bff` was not changed, so Go checks were not run.

The streaming flag defaults off. Kafka is an optional single-node KRaft profile. Nothing in this matrix is exactly-once, HA, NetworkPolicy enforcement, multi-tenant isolation, or production-ready.

## Branches and commits

| Branch | Commit | Base |
| --- | --- | --- |
| `feat/phase9-streaming-knowledge` | `fb30da2`, `8d17cf7` | `feat/phase8-interoperability` |
| `feat/phase10-stream-processing` | `7c7015c` | `feat/phase9-streaming-knowledge` |
| `feat/phase11-proactive-review` | `5b549a6` | `feat/phase10-stream-processing` |
| `feat/phase12-enterprise-evidence` | `8c6419b` plus the final evidence commit | `feat/phase11-proactive-review` |

## Matrix

| Milestone | Result | Evidence |
| --- | --- | --- |
| 0 baseline | PASS for local ruff, pytest, eval, and architecture tests before the streaming code. Docker **BLOCKED** | [phase-9-derived-acceptance.md](./phase-9-derived-acceptance.md) |
| 9 streaming knowledge | PASS in process for the 13 acceptance rows. Later recheck: Postgres tests, one Kafka publish/poll, and one live Qdrant/Neo4j apply also passed. See the recheck notes in the phase evidence. | [phase-9-evidence.md](./phase-9-evidence.md), [ADR-017](../../architecture/adr/ADR-017-transactional-outbox-and-optional-kafka.md) |
| 10 one join | PASS in process. Debezium, Apicurio, and Flink not installed. The supplier join was not replayed through Kafka. | [phase-10-evidence.md](./phase-10-evidence.md), [ADR-018](../../architecture/adr/ADR-018-python-stream-enrichment.md) |
| 11 read-only review | PASS in process on the memory ledger. MOCK model. `agent_run_triggers` exists in Postgres with 0 rows. A Kafka-driven review was not started. | [phase-11-evidence.md](./phase-11-evidence.md), [ADR-019](../../architecture/adr/ADR-019-readonly-supplier-review.md) |
| 12 deployment evidence | `streaming` profile started. Idle dump/restore of both schemas matched row counts (restore 1648.1 ms, not a guarantee). Other Compose profiles were not started. Strimzi deferred. The broker process runs as root so it can format the volume. | [phase-12-evidence.md](./phase-12-evidence.md), [ADR-020](../../architecture/adr/ADR-020-single-node-kraft.md) |
| Final journey | PASS. See below | `tests/test_phases_9_12_journey.py` |

## Final commands

From `app/backend`, after the journey test was added:

```powershell
$env:OTEL_SDK_DISABLED='true'
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evals.run_eval --report ..\..\tmp\final-eval-report.json
```

From the repository root:

```powershell
$env:PYTHONPATH='tools/diagrams;app/backend'
app/backend/.venv/Scripts/python.exe -m pytest -q tests/architecture
```

| Command | Result |
| --- | --- |
| ruff | All checks passed |
| pytest | **283 passed / 12 skipped** (46.71s) |
| eval | Exit 0. `llm` `mock://mock-graph-rag`, embeddings MOCK, 16 cases, `failures` `[]`, `acl_leaks` 0, `retrieval_recall` 1.0. Report: `tmp/final-eval-report.json` (not committed) |
| architecture | **69 passed** (8.27s) |
| `kp/agent/graph.py` and the Helm chart | Not changed. Diagrams were not rebuilt |
| BFF | Not changed. `go test` was not run |

## Journey

`tests/test_phases_9_12_journey.py` passed (1 test, 0.66s) before the full suite. It uses the in-memory bus, not Kafka.

| Step | Observed |
| --- | --- |
| Publish `sup-pol-002` with the original fixture text | One `supplier_policy.changed` outbox event carries that text |
| Stopped consumer | Fenced read is empty and no review run is created |
| Drain | Fenced read returns the fixture text. One supplier link is `published` |
| Review | One ledger run succeeds with `evaluation_mode` MOCK and zero side effects |
| Duplicate | The same event returns the same `run_id` |
| Revoke by `compliance_officer` | Fenced read is empty and the old event does not start a run |
| Sanitized eval | `evals.feedback_cli promote` writes a MOCK case under `tmp/phases-9-12-journey/`. The fixture sentence is not in that case |

## Deferrals

Debezium, Apicurio, Flink, and Strimzi are not dependencies. Licenses are Apache 2.0 and no versions are pinned because they are not installed. Reasons are in ADR-018 and ADR-020.

## Unresolved earlier gates

| Item | Status |
| --- | --- |
| Local Kafka round trip | PASS. One event, Python 3.12 container, Compose broker. Not the Phase 11 trigger. |
| Local Postgres streaming schema and trigger table | PASS. Port 54328. Trigger table present, 0 rows. |
| Live Qdrant and Neo4j incremental apply | PASS. One document revised, a second left in place, then the first revoked. |
| Backup/restore | PASS for one idle dump and restore. Dump 1482.8 ms, restore 1648.1 ms. Not an RPO or RTO guarantee. |
| NetworkPolicy enforcement | NOT_VERIFIED |
| Phase 4 live LiteLLM + Ollama + Flagd | BLOCKED |
| Phase 5 live ADK model tool-calling | NOT_VERIFIED |
| Phase 6 Compose restart drill | BLOCKED |
| Live Grafana | BLOCKED |
| Compose interop processes and Helm install | NOT_VERIFIED. Helm template only |
| vLLM GPU | NOT_VERIFIED |
| This change on Python 3.12 | CI job `backend` on pull request 21: 295 passed. The local Kafka test also ran in `python:3.12-slim`. The laptop venv remains 3.14.6. |
| Local `uv sync --extra streaming` | BLOCKED. `aiokafka==0.12.0` did not build on this machine (MSVC 14.0 missing). `uv lock --check` passed |

## Rollback

`STREAMING_KNOWLEDGE` defaults off, which leaves ingest on the write-through path. The backup drill dropped `streaming_knowledge` and `agent_platform` with `DROP SCHEMA ... CASCADE` and restored them from `pg_dump`. The env-gated down migrations were not used.
