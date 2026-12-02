---
name: kafka-outbox
description: >-
  Explains the Coraium transactional outbox, relay, and consumer, including
  duplicate and stale handling. Use when editing kp/streaming or discussing
  Kafka, replay, or revoke lag.
paths:
  - "app/backend/kp/streaming/**/*.py"
---

# Kafka and outbox

ADR-017 and ADR-020. `STREAMING_KNOWLEDGE` defaults off. The default ingest path does not call this package (`streaming/worker.py` exits if the flag is off).

`Relay.run_once` claims unpublished rows, `bus.publish`, then `mark_published`, inside batch and time bounds. `BoundExceeded` stops a nested publish.

`Consumer.handle_one` quarantines an incompatible event and treats a repeated event id as a duplicate. A crash before commit must not make the document readable. See the Phase 9 evidence for which of those cases ran in memory versus on Postgres or Kafka.

Kafka is an optional single-node KRaft profile. Not exactly-once. Not HA.

## Stop

Do not add Debezium, Flink, or Strimzi. Do not wipe the outbox to recover a consumer.
