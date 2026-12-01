# Design: Phase 9 streaming knowledge

## Topology

```text
ingest_one / vision                (flag off: write-through, unchanged)
        |
        | STREAMING_KNOWLEDGE=1
        v
streaming_knowledge.document_heads + outbox     one transaction
        |
        v
bounded relay  -->  optional apache/kafka:3.9.1 KRaft (one node)
        |
        v
bounded consumer --> Qdrant delete_by_doc_id + upsert_chunk
                 --> Neo4j upsert_document
                 for that doc_id only
        |
        v
fence: projection version == head version, status published, can_access
```

When the bootstrap server is empty, the relay uses an in-process bus with the same batch, time, and concurrency caps. That bus is how unit tests run. It is not a claim that Kafka was reached.

## Trust

| Input | Trusted as |
| --- | --- |
| Postgres head | Version, classification, allowed roles, status |
| Authenticated principal | The caller passed to `can_access` |
| Event payload | Data to project. Not a role and not an authorization decision |
| Projection row | Searchable only when its version equals the head |

## Fail closed

- Flag off: no outbox write and no broker import on the request path.
- Head and outbox are one transaction. A failure writes neither.
- Stale, revoked, quarantined, or unauthorized reads return no text.
- A poison event is stored in `streaming_knowledge.quarantine` and the offset advances.
- Partial projection (staged, not committed) is not returned.

## Rollback

1. Leave `STREAMING_KNOWLEDGE` unset. Ingest uses write-through again.
2. Stop the relay and consumer. The head remains the authorization source.
3. `rollback_quarantine` removes one poison row and does not un-apply later events.
4. Dropping the schema requires `STREAMING_MIGRATION_DOWN=1` and deletes only `streaming_knowledge`.
