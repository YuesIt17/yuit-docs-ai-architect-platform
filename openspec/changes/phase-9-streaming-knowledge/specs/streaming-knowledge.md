# Streaming knowledge

A streaming read is returned only when the projection matches the authoritative head.

## Requirements

### Requirement: Default path

The system MUST keep the existing ingest and retrieval behavior when `STREAMING_KNOWLEDGE` is off.

### Requirement: One transaction

The system MUST commit the document head and the outbox row together, or roll both back.

### Requirement: Compatible events

The system MUST reject a payload whose schema version or required fields are not the version this process understands.

### Requirement: Bounds

The relay and the consumer MUST stop at a batch size, a batch count, a time budget, and a concurrency cap.

### Requirement: Idempotent projection

The system MUST NOT apply the same event twice, and MUST NOT let an older version replace a newer projection.

### Requirement: One document

A Qdrant or Neo4j update from the consumer MUST touch only the event's `doc_id`.

### Requirement: Fence

The system MUST deny a streaming read when the projection version differs from the head, the head is not `published`, or `can_access` fails.

### Requirement: Recovery

A crash before the projection commit MUST leave the document unauthorized. Replay from the outbox MUST rebuild up to the recorded head. A revoke committed while the consumer is stopped MUST be denied on read. A poison event MUST be quarantined without blocking the next event.
