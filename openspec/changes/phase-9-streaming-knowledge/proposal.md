# Proposal: Phase 9 streaming knowledge

## Problem

A knowledge write has no authoritative version. A reader cannot tell a stale Neo4j or Qdrant projection from the current document, and there is no revoke that denies the read while a consumer is stopped.

## User

Platform maintainers who need an optional, testable update path without changing default ingestion.

## Boundaries

- `STREAMING_KNOWLEDGE` defaults off.
- One Postgres transaction writes the document head and the outbox row.
- One optional single-node KRaft broker. No Strimzi and no Helm Kafka.
- The consumer updates one `doc_id`. It does not call `replace_all` or `push_all`.
- Retrieval on this path returns a hit only when the projection version matches a published head and `can_access` passes.

## Non-goals

Exactly-once delivery, multi-broker HA, NetworkPolicy enforcement, Debezium, Flink, Apicurio, and a production-ready label.

## Alternatives considered

| Option | Why not |
| --- | --- |
| Debezium next to the application write | A second publisher for the same change |
| Keep only the Redis memory mirror | It does not delete and it is not the authoritative version |
| Make Kafka the default ingest path | Default tests and the laptop profile must keep working with the flag off |

## Acceptance

AC1–AC13 in [phase-9-cursor.md](../../../docs/agent-platform/phase-9-cursor.md).
