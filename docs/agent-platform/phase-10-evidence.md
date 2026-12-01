# Phase 10 verification — 2026-12-01

Branch `feat/phase10-stream-processing`, stacked on Phase 9. Decision: [ADR-018](../../architecture/adr/ADR-018-python-stream-enrichment.md).

Windows 10.0.26200. Backend tests used `app/backend/.venv` (Python 3.14.6). CI remains Python 3.12. No cloud API key. Docker daemon was still down, so Postgres and Kafka were not started. The join below is the in-memory store. The Postgres table is `streaming_knowledge.supplier_policy_links` in migration `002_supplier_policy_links.sql`. That migration was not applied to a live database in this run.

The fixture text is the existing `sup-pol-002` excerpt from `load_supplier_corpus`. No new policy prose.

## Workload

One `publish_document` with a supplier id writes one `supplier_policy.changed` outbox event in the same transaction as the head. The Python consumer writes one row: supplier id, policy `doc_id`, policy version. There is no second publisher. Debezium, Apicurio, and Flink are not in `pyproject.toml`.

The Phase 9 fence is unchanged. This slice adds no cache tier.

## Tests

`tests/test_phase10_enrichment.py` (5 passed, 0.42s, then the metric sample below):

| Check | Result |
| --- | --- |
| One `supplier_policy.changed` event, original fixture text | PASS |
| Join row `supplier-fixture` / `sup-pol-002` / version 1 / `published` | PASS |
| Older version with a new event id leaves the stored version | PASS |
| Same event id does not write a second row | PASS |
| Revoke by `compliance_officer` sets the link `revoked` and the fenced read is empty | PASS |
| Replay of the outbox matches the live link | PASS |
| `debezium`, `apicurio`, and `flink` absent from `pyproject.toml` | PASS |

Postgres apply of migration 002: the later recheck created `streaming_knowledge.supplier_policy_links` (the backup drill dropped and restored it). The supplier join itself was not replayed through Kafka. The broker round trip is the Phase 9 publish/poll test only.

## Measured Python path

One in-process sample, memory bus, MOCK embeddings not on this path. Recorded by `test_python_join_records_lag_cpu_and_memory` to `tmp/phase10-metrics.txt` (gitignored):

| Field | Value |
| --- | --- |
| Samples | 2000 supplier ids, one document each, then one drain |
| Wall | 186.162 ms |
| Per event (wall / 2000) | 0.093 ms |
| CPU (`time.process_time`) | 187.500 ms |
| tracemalloc peak | 2,641,187 bytes |

CPU is slightly above wall. Both clocks are what the process reported; this is one laptop sample, not a capacity result. Freshness of the Phase 9 authorized read was not remeasured here. The earlier full-suite fence sample remains **0.062 ms**. This join does not add a cache in front of that fence.

## Deferral

| Option | Decision | Why |
| --- | --- | --- |
| Debezium | Not adopted | The application already commits the outbox. CDC would be a second publisher. Apache License 2.0. No version pinned because it is not installed. |
| Apicurio Registry | Not adopted | One producer family. `validate_event` stays in `kp/streaming/events.py`. Apache License 2.0. No version pinned because it is not installed. |
| Flink | Not adopted | The join is one row keyed by supplier id. No checkpoint across a cluster, no event-time window, no late-event rule, no multi-operator replay, and the sink is idempotent on supplier id. Apache License 2.0. No version pinned because it is not installed. |

Revisit Flink only if a later workload needs those properties. That is a new ADR.

## Commands

From `app/backend`:

```powershell
$env:OTEL_SDK_DISABLED='true'
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
```

Full suite before the 2000-sample metric edit: **271 passed / 12 skipped** (42.85s). Ruff: all checks passed. The metric test was then rerun at 2000 samples and passed. Python 3.12: **NOT_VERIFIED**. `kp/agent/graph.py` and the Helm chart were not changed, so diagrams were not rebuilt.

## Unresolved gates (not promoted)

Same list as [phase-9-evidence.md](./phase-9-evidence.md). Nothing in this slice starts the broker, Qdrant, Neo4j, LiteLLM, Flagd, Grafana, or the Phase 6 restart drill.
