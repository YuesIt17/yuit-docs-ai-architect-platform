# ADR-018: Keep the supplier-policy join in the Python consumer

## Status

Accepted

## Context

Phase 9 already publishes one outbox event per knowledge change and applies it in a bounded Python consumer. Phase 10 needs one stateful slice: a supplier id joined to the current policy document version. The fixture text is the existing synthetic `sup-pol-002` excerpt. The question is whether that slice needs Debezium, a schema registry, or Flink.

## Selection criteria

- One publisher for the logical change
- The join is one row keyed by supplier id
- Versioned payloads and a compatibility test already live in the repo
- A laptop-sized process, with a measured lag for this join

## Options

| Option | Pros | Cons |
| --- | --- | --- |
| **Python consumer writes the join row** | Same outbox event. No second publisher. The row is idempotent on event id and ignores an older version | The process is not a checkpointed stream runtime |
| Debezium / Kafka Connect | Captures commits without an application publisher | The application already commits the outbox. CDC would publish the same change again |
| Apicurio Registry | Central schema review | One producer family. Schemas and the compatibility test are already in `kp/streaming/events.py` |
| Flink | Checkpoints, event-time windows, late events | This join is one row. It has no window, no timer, and no late-event rule |

## Decision

Do not adopt Debezium, Apicurio, or Flink for this slice.

- Debezium is not added. The application owns the write. A connector would be a second publisher. Debezium is Apache License 2.0. No Debezium version is pinned because it is not installed.
- Apicurio Registry is not added. It is Apache License 2.0. No registry image or version is pinned because it is not installed. Compatibility stays the in-repo `validate_event` check.
- Flink is not added. It is Apache License 2.0. No Flink version is pinned because it is not installed. Revisit Flink if a later workload needs checkpoint recovery across a cluster, event-time windows, late events, bounded state larger than one row per key, replay of a multi-operator graph, or a sink that is not idempotent on a primary key. This join is one row keyed by supplier id. None of those showed up.

The Python path keeps the Phase 9 fence. There is no new cache tier. A revoked policy is not a published link and is not readable.

## Consequences

- Lag, CPU time, and tracemalloc peak for the Python join are the numbers in [phase-10-evidence.md](../../docs/agent-platform/phase-10-evidence.md). They are an in-process sample, not a cluster benchmark.
- Adding any of the three later is a new ADR, not a silent dependency.
