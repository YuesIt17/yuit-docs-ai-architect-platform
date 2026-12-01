# ADR-020: Keep Kafka on one KRaft node

## Status

Accepted

## Context

Phase 9 added an optional broker for the knowledge outbox. The workload is one document change at a time, plus one supplier-policy row and one read-only review. The question is whether that needs Strimzi or more than one broker.

## Decision

Stay on the Compose profile `streaming`.

| Fact | Value in this repo |
| --- | --- |
| Image | `apache/kafka:3.9.1` |
| Mode | Single-node KRaft. `KAFKA_PROCESS_ROLES` is `broker,controller`. Quorum voters: `1@kafka:9093` |
| Cluster id | `4L6g3nShT-eMCtK--X86sw` |
| Heap requested by Compose | `-Xmx512M -Xms512M` |
| Volume | named volume `streaming_kafka` mounted at `/tmp/kafka-logs` |
| Host listener | `127.0.0.1:9094`, protocol PLAINTEXT. Internal listener `kafka:9092` |
| Replication | offsets and transaction state replication factor 1. Partitions: 1 |

Strimzi is not adopted. It is Apache License 2.0. No Strimzi version is pinned because it is not installed. A second broker, a Kubernetes operator, and a NetworkPolicy proof are a different design. Docker Desktop's CNI does not enforce NetworkPolicy, and this decision does not claim that it does.

The profile is off unless Compose is started with `--profile streaming`. The application flag `STREAMING_KNOWLEDGE` also defaults off.

## Consequences

- This is not HA and not production-ready.
- Backup, restore, and a live stop of the broker were not measured here. The commands are in [streaming-runbook.md](../../docs/agent-platform/streaming-runbook.md). RPO and RTO are not claimed.
- Moving to Strimzi or to more than one broker needs a new ADR.
