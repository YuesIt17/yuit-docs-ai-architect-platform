# Journey: ingestion, outbox, and replay

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

Two write paths. The flag chooses.

## Default (flag off)

`STREAMING_KNOWLEDGE` defaults off. `streaming/worker.py` `main` exits if it is off. `ingest_documents` in `kp/worker.py` write-through updates the store. Phase 9 AC1 says ingest without a publisher still write-through. That was a unit result, not a live broker result.

`app/infra/postgres/init.sql` has an older outbox shape. ADR-017 says the streaming outbox is schema `streaming_knowledge`, not that init table.

## Optional streaming

`KnowledgeStream.publish_document` writes a head and an outbox row together in the store implementation (`publish_upsert`). `Relay.run_once` claims a batch, publishes to the bus, then `mark_published`. Bounds: batch size, max batches, time budget, and `ConcurrencyGate`. Exceeding the gate raises `BoundExceeded`.

The bus is `InMemoryBus` unless a Kafka bus is constructed (`KafkaBus` in `kp/streaming/bus.py`). Kafka in this repo is one KRaft node (ADR-020). Delivery wording in the evidence is at-least-once on one node.

`Consumer.handle_one` returns:

| Return | Meaning |
| --- | --- |
| `applied` | Staged, committed, marked applied |
| `duplicate` | `already_applied` for that event id |
| `stale` | Event version is older than or equal to the committed version |
| `quarantine` | `IncompatibleEvent` |
| `crashed` | Crash before commit, live writer error, or a deferred review |

A crash before commit must not authorize a read. Redelivery applies once. Phase 9 records those cases in process. Postgres and live Qdrant or Neo4j rows in that first matrix were BLOCKED. A later recheck note in the roadmap says Compose Postgres, Qdrant, and Neo4j were started. Read `phase-9-evidence.md` before promoting a row.

Supplier enrichment (phase 10) is `project_supplier` on `supplier_policy.changed`. It was not replayed through Kafka in that evidence file.

## Exercise

On paper, order these calls inside `run_once`: `claim_unpublished`, `publish`, `mark_published`. Then open `relay.py` and check the order. Say what a crash after `publish` and before `mark_published` implies for the next claim. Do not drop a table.
