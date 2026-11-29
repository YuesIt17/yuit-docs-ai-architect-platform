# ADR-015: Durable agent runs and human approval

## Status

Accepted

## Context

LangGraph checkpoints and the in-process ADK session service are runtime internals. Celery already delivers document ingestion (`kp.ingest_documents`) at least once. Neither store is a platform run ledger: a human approval, a crashed worker, and a simulated side effect need a record that survives process restarts and does not depend on deserializing framework state.

Phase 6 proves one vertical slice. A caller asks `engineering-policy-reviewer` to record a synthetic policy acknowledgement. The worker prepares a fixture-backed proposal, a different person approves an exact version and digest, and the platform inserts one demo row. Live model tool-calling is out of scope for this decision.

## Selection criteria

- Survive API and worker restarts without executing the simulated action twice
- Keep `/v1/jobs` and `kp.ingest_documents` unchanged
- Bind approval to a person, a version, and a digest
- Fail closed when Flagd or the run database is unavailable
- No new database, queue, or workflow engine

## Options

| Option | Pros | Cons |
| --- | --- | --- |
| **PostgreSQL ledger + lease worker** | Transactions can commit the status change and the demo insert together; fencing is a compare-and-swap | A polling worker instead of the existing Celery app |
| PostgreSQL ledger + Redis/Celery delivery | Reuses the ingestion broker | Approval waits and the side-effect transaction do not fit `kp.ingest_documents`; a second task on that worker couples recovery to ingestion |
| Redis or in-process tasks only | Small | A restart or a lost key drops the approval and cannot enforce a unique side effect |

## Decision

Use a PostgreSQL ledger in schema `agent_platform` and a separate polling worker (`python -m kp.runs.worker`). Celery remains the ingestion queue. Redis is not on the run path. Temporal is not introduced. There is no outbox: the only side effect is a row in the same database.

The ledger is authoritative. LangGraph checkpoints and ADK sessions are not read or written by this flow. ADK still cannot resume a model turn. Resume means a new worker attempt at the approval boundary.

Identifiers:

- `run_id` identifies the ledger row.
- `request_id` identifies one HTTP request.
- `session_id` is an optional client correlation field. It is not a LangGraph thread and not an ADK session.

States are `queued`, `running`, `waiting_approval`, `resuming`, and terminal `succeeded`, `failed`, and `cancelled`. Terminal rows do not change. Every mutation compare-and-swaps `state_version`. A worker claim also stores a `lease_token` and `lease_expires_at`. A save that requires the lease fails when the token differs or the lease has expired, including after another worker has claimed the run.

Delivery is at-least-once. The simulated action is deduplicated by a unique `side_effect_key` inserted in the same transaction as `resuming → succeeded`. This is not an exactly-once guarantee for arbitrary external effects.

Idempotency keys are unique per initiating user. The same key and same request digest return the original run. The same key with a different digest conflicts. Another user may reuse the key string.

Approval is a stored decision by a `compliance_officer` who is not the initiator. The client sends the expected version and action digest. The digest covers the action kind, agent, manifest version, initiator, matched document ids, and input digest. It does not cover fixture text or gateway text. Reject reasons are an enum. Expiry, a stale digest, a stale version, and a second decision do not insert the side effect.

The worker rechecks the kill switch, agent flag, manifest allowlist, approver role, digest, and expiry immediately before the insert. Fixture text is untrusted data. Gateway mock or failover text is not evidence and cannot authorize the insert. Evaluation does not call a model.

Migrations are versioned SQL applied on first use under an advisory lock. They create only `agent_platform` objects. The down script refuses to run unless `AGENT_RUN_MIGRATION_DOWN=1`. The default process store is in-memory so existing tests and demo startup do not require Postgres. `AGENT_RUNS_BACKEND=postgres` selects the ledger.

Audit rows for this flow are stored in the ledger. Chat audit remains in-memory. Rows are retained until an operator drops the test schema. There is no TTL job in this slice.

Cancellation moves a non-terminal run to `cancelled` when the compare-and-swap succeeds, which prevents a later side effect. It does not cancel an in-flight LangGraph or ADK model call, because this slice does not start one.

Design views that match this decision, and are not themselves runtime evidence, are in [phase-6-system-design.md](../../docs/agent-platform/phase-6-system-design.md). The platform C4 model under `architecture/diagrams/` is unchanged. This slice does not edit `kp/agent/graph.py` or the Helm chart.

## Consequences

- (+) A restarted worker can see the run, the event history, and whether the demo insert already committed.
- (+) Ingestion jobs stay on their current queue and routes.
- (−) Two workers can both attempt a run; only the lease holder can commit, and the unique key keeps the demo insert at one row.
- (−) The network sandbox on the manifest stays declarative. This slice does not add process or egress enforcement.
- (−) Live model tool-calling, Ollama, and vLLM are not part of this design and are not verified by it.
