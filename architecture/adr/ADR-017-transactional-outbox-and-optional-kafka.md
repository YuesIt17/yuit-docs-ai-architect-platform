# ADR-017: Transactional outbox and optional single-node Kafka

## Status

Accepted

## Context

Knowledge writes update memory and, when `STORE_BACKEND=live`, write Neo4j and Qdrant in the request. The only incremental fan-out is the Redis stream `kp:ingested-documents`, which mirrors inserts and does not delete. The `outbox` table in `app/infra/postgres/init.sql` is unused and is not mounted by Helm or Compose. Phase 9 needs an authoritative document version, a revoke, and a way to rebuild projections without a second publisher.

## Selection criteria

- Default ingestion stays the current write-through path
- The authoritative row and the event commit or roll back together
- Projections update one `doc_id` at a time
- A read is denied when the projection is stale, the head is not published, or `can_access` fails
- The broker is optional and fits a laptop. No HA claim

## Options

| Option | Pros | Cons |
| --- | --- | --- |
| **Postgres head + outbox, optional KRaft** | One publisher. The existing path stays when the flag is off. Replay reads the outbox | A relay can deliver a message more than once. One broker is not HA |
| Keep inline Neo4j and Qdrant writes | Already tested | No authoritative version, no revoke that beats a lagging projection, no replay |
| Debezium beside the application write | Database captures the change | A second publisher for the same logical write |
| Redis stream as the only log | Already used for the memory mirror | Not the authoritative store, and it does not carry deletes |

## Decision

`STREAMING_KNOWLEDGE` defaults off.

- Off: `ingest_one` and the vision upsert keep today's write-through.
- On: the same callers commit `streaming_knowledge.document_heads` and `streaming_knowledge.outbox` in one transaction. Neo4j `upsert_document` and Qdrant `delete_by_doc_id` plus `upsert_chunk` run only in the consumer, for that `doc_id`. The consumer does not call `replace_all` or `push_all`.
- `revoke_document` is the delete path and requires `compliance_officer`. A streaming read checks the head, not a role on the event.
- Kafka is an optional Compose profile: one `apache/kafka:3.9.1` KRaft broker. No ZooKeeper, no second broker, no Strimzi, no Helm Kafka workload. The client library is the `streaming` extra (`aiokafka`). The default process does not import it.
- Delivery is at-least-once on a single node. It is not exactly-once and it is not HA.

The schema is applied by the streaming store. It does not pretend the unused `init.sql` outbox is live.

## Consequences

- A crash before the projection commit leaves the document unauthorized. Redelivery applies the same event once.
- Poison payloads are quarantined and do not block later events on the partition.
- Cache keys include the knowledge version, the model, and the prompt version. A revoke misses even if an old key is still stored.
- Live Qdrant, live Neo4j, and a running broker were not part of the local 2026-12-01 proof. See [phase-9-evidence.md](../../docs/agent-platform/phase-9-evidence.md).
