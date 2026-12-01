# Streaming runbook

This runbook is for the optional single-node path. It is not a production recovery procedure. `STREAMING_KNOWLEDGE` stays off unless a process sets it.

## What is authoritative

- Postgres schema `streaming_knowledge` holds document heads and the outbox.
- Postgres schema `agent_platform` holds runs and the read-only trigger identity.
- Qdrant points and Neo4j nodes for one `doc_id` are projections. Replay may rebuild them from the outbox up to the head version.
- A cache key includes the knowledge version. A revoke misses even if an old key is still present.

## Limits

- Delivery is at-least-once on one node. It is not exactly-once and not HA.
- The consumer stops at its batch size, batch count, time budget, and concurrency gate.
- Replay does not publish a second event. It folds the outbox and skips an incompatible payload.
- A quarantined payload stays out of the projection until `rollback_quarantine` removes that row.
- The read-only review does not publish another `supplier_policy.changed` event. Causal depth of a review run is 1.
- Dropping `streaming_knowledge` requires `STREAMING_MIGRATION_DOWN=1`. Dropping `agent_platform` requires `AGENT_RUN_MIGRATION_DOWN=1`.

## Deletion

- `revoke_document` is the delete path. The caller must be `compliance_officer`.
- Revoke writes a head with status `revoked` and a `document.revoked` outbox event. The supplier link for that document is marked `revoked` when the consumer applies it.
- A fenced read of a revoked head is empty.
- Orphan projections: a projection row whose version is not the current head is not returned. This runbook does not claim a cluster-wide orphan sweep. No such sweep was run.

## Retention

Kafka log retention and Postgres backup retention were not configured. The Compose broker is one KRaft node with volume `streaming_kafka`. There is no second replica. The service runs as root (`user: "0:0"`) because `appuser` cannot format that volume and the image cannot drop privileges afterwards.

## Backup and restore

A later recheck on 2026-12-01 ran this against the idle Compose database. Dump 1482.8 ms, drop 1027.5 ms, restore 1648.1 ms. Row counts matched (1 head, 1 outbox, 0 triggers, 6 runs). The database was idle, so that restore time is not an RTO guarantee and there is no measured recovery-point window.

```powershell
docker info
docker compose -f app/infra/docker-compose.yml --profile streaming up -d knowledge-db
docker compose -f app/infra/docker-compose.yml exec knowledge-db pg_dump -U kp -d knowledge -n streaming_knowledge -n agent_platform
```

A restore would load that dump into an empty `knowledge` database and then restart the consumer so it replays from the outbox. Those steps were not executed. RPO and RTO are **not measured**.

## Stop and restart

Not run against a live broker, Postgres, or projection store. The in-process smoke records one stopped consumer: a read before `drain` is empty, and the read after `drain` returns the document. See [phase-12-evidence.md](./phase-12-evidence.md).
