# Phase 6 system design

These views describe the implemented ledger in [ADR-015](../../architecture/adr/ADR-015-durable-agent-runs-and-approval.md). They are design drawings. Passing tests are recorded in [phase-6-evidence.md](./phase-6-evidence.md). A diagram is not a runtime result.

The platform C4 model under `architecture/diagrams/` stays the Knowledge Platform view. This file does not replace it and does not edit generated SVG. `kp/agent/graph.py` and the Helm chart are unchanged.

Deviations from a generic queue-and-adapter sketch:

- Dispatch is a Postgres lease (`FOR UPDATE SKIP LOCKED`), not Redis or Celery. Celery remains ingestion only.
- The worker reads synthetic fixtures with `search_policy`. It does not call the LangGraph or ADK runtime for this action.
- Approval columns sit on `agent_runs`. There is no separate approval table.
- The simulated effect is a row in `agent_run_side_effects`, committed in the same transaction as `resuming` to `succeeded`.
- An expired lease on `running` or `resuming` keeps that status and replaces the lease token. It does not move `resuming` back to `running`.
- Approval expiry cancels the run. It does not move it to `failed`.
- Ollama, vLLM, and cloud model routes are excluded. A LiteLLM mock cannot authorize the insert.

## 1. Containers and trust boundaries

Purpose: show who may create a run, who may approve it, and which store is authoritative.

Assumptions: demo bearer roles. `category_manager` or `compliance_officer` may create. Only a `compliance_officer` who is not the initiator may approve. Everyone else who reads a run gets 404.

Trust boundary: the API checks role, digest, version, and flags before it writes. The worker checks them again before the insert. The caller does not write the ledger directly.

Data flow: create inserts one `agent_runs` row and one event. The worker claims that row. Approval updates the same row. The side effect is a second row in the same database.

Consistency: compare-and-swap on `state_version`, plus `lease_token` when the worker holds the lease. The default `AGENT_RUNS_BACKEND=memory` process store is not this picture and is not durable.

Failure modes: database down returns 503 and writes nothing. Flagd timeout or HTTP error fails closed. A crash loses only the uncommitted transaction.

Status: implemented. Postgres integration passed for crash, fencing, and one side-effect row. The Compose API-container restart did not finish. See the evidence file.

```mermaid
flowchart TB
  subgraph callers [Callers]
    Requester[Create role]
    Approver[Different compliance officer]
  end
  subgraph apiProc [API process]
    API[FastAPI agent-runs routes]
    Auth[Server-side admission and approval checks]
    MemAudit[In-memory audit mirror]
  end
  subgraph pg [PostgreSQL schema agent_platform]
    DB[(Runs events side effects and audit)]
  end
  Worker[Lease worker]
  Flagd[Flagd bulk OFREP]
  Fixtures[Synthetic policy fixtures]
  SSE[Authorized GET and SSE]
  Mem[In-memory store when backend is memory]
  Models[Ollama vLLM and cloud models]

  Requester --> API
  Approver --> API
  API --> Auth
  Auth --> DB
  Worker --> DB
  Worker --> Flagd
  Worker --> Fixtures
  DB --> SSE
  SSE --> Requester
  API --> MemAudit
  Worker --> MemAudit
  Auth -.-> Mem
  Worker -.-> Models
```

`Mem` is the default test store. It is not durable state. `Models` is not called. The dotted edges are exclusions, not a live path.

## 2. Successful approval

Purpose: two principals, a persisted digest, and a second policy check inside the worker.

Assumptions: the API and the worker are separate processes when `AGENT_RUNS_BACKEND=postgres`. They share the database, not process memory. Evaluation does not call a model, so a model answer cannot authorize the insert.

Trust boundary: approve checks the approver, the expected version, and the action digest. The worker rechecks role, Flagd, the allowlist, the digest, and expiry before the insert.

Consistency: approval is one compare-and-swap from `waiting_approval` to `resuming`. The insert and `resuming` to `succeeded` commit together.

Failure modes: self-approval, a stale digest, a stale version, expiry, and a kill switch do not insert. A kill switch during the wait denies approval and leaves the run waiting.

Status: the memory happy path and the Postgres "approve while the worker is idle, then resume" test passed. A full Compose stop/start of the API container did not.

```mermaid
sequenceDiagram
  actor Requester
  actor Approver
  participant API as Agent Run API
  participant DB as PostgreSQL ledger
  participant W as Worker
  participant Policy as Policy and Flagd
  Requester->>API: POST create with idempotency key
  API->>DB: Insert queued run and event
  DB-->>API: run id and version
  API-->>Requester: 202 Accepted
  W->>DB: Claim lease and set running
  W->>Policy: Read fixtures and flags
  Policy-->>W: Proposal only
  W->>DB: Store digest and waiting_approval
  Approver->>API: Approve expected version and digest
  API->>Policy: Check actor scope expiry and flags
  Policy-->>API: Allow
  API->>DB: Compare-and-swap to resuming
  W->>DB: Claim resuming run
  W->>Policy: Recheck before insert
  Policy-->>W: Allow
  W->>DB: Insert unique side effect and set succeeded
  API->>DB: Read run and events
  API-->>Requester: Final status
```

The side effect stays inside the ledger transaction. There is no second service and no outbox.

## 3. State machine

Purpose: the legal persisted transitions in `kp/runs/models.py`. Code enforces them. This drawing does not.

Assumptions: terminal `succeeded`, `failed`, and `cancelled` do not change. Reject and expiry are `cancelled` with a reason, not a separate status.

Lease reconciliation: a claim of `queued` moves to `running`. A claim of an expired `running` or `resuming` lease keeps that status, increments `attempt_count`, and stores a new `lease_token`. If `attempt_count` is already at `max_attempts`, or `deadline_at` has passed, the claim fails the run instead.

Status: the transition table is unit-tested. Postgres tests cover claim after a new connection, deadline failure, and resume after approval.

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running: worker claims
  queued --> cancelled: cancel
  queued --> failed: deadline or retries
  running --> waiting_approval: proposal committed
  running --> failed: retries exhausted
  running --> cancelled: cancel before effect
  waiting_approval --> resuming: valid human approval
  waiting_approval --> cancelled: reject expire or cancel
  resuming --> succeeded: effect committed
  resuming --> failed: recheck denied or retries
  resuming --> cancelled: cancel before effect
  succeeded --> [*]
  failed --> [*]
  cancelled --> [*]
```

## 4. Redelivery and one simulated effect

Purpose: at-least-once claims with one database effect.

Guarantee: at most one `agent_run_side_effects` row per run, because `side_effect_key` and `run_id` are unique and the insert shares the success transaction. This is not exactly-once for an effect outside PostgreSQL.

Crash before the proposal commits: the lease expires, another claim continues, and no side-effect row exists yet. Crash after the proposal and before the insert: approval can still be stored, and the next claim inserts once. Crash after the commit and before the worker acknowledges: the row is already committed, a later claim sees the terminal run or the unique key, and does not insert again. A late write with the old `lease_token` fails compare-and-swap.

Status: Postgres tests `test_crash_before_and_after_the_side_effect_inserts_once`, `test_two_workers_fence_the_same_run`, and `test_duplicate_delivery_keeps_one_row_and_redis_is_unused` passed. The memory suite covers the same fence with an in-process store.

```mermaid
sequenceDiagram
  participant W1 as Worker 1
  participant DB as PostgreSQL ledger
  participant W2 as Worker 2
  W1->>DB: Claim with lease token A
  DB-->>W1: Token A granted
  Note over W1: Crash before the effect commits
  W2->>DB: Claim after expiry with token B
  DB-->>W2: Token B granted
  W1->>DB: Late write with token A
  DB-->>W1: Reject stale token
  W2->>DB: Commit unique effect key and succeeded
  DB-->>W2: One row
  W2->>DB: Deliver the same effect key again
  DB-->>W2: Key exists so no second row
```

## 5. Persistence model

Purpose: the tables in `app/backend/kp/runs/migrations/001_agent_runs.sql`. Schema `agent_platform` only. LangGraph checkpoint tables in `public` are not altered.

Uniqueness: `(idempotency_principal, idempotency_key)` on `agent_runs`. Events are unique on `(run_id, seq)`. `side_effect_key` is the primary key and `run_id` is also unique, so one run has at most one effect. The only allowed `action_kind` is `record_demo_policy_acknowledgement`.

Indexes: `agent_runs_due_idx` on `(status, created_at)` supports the due scan. The scan also filters `lease_expires_at`. There is no separate lease index in this slice. Approval expiry scans `waiting_approval` plus `approval_expires_at`.

Access: no list API. A read is allowed for the initiator or a `compliance_officer`.

Retention: rows stay until `001_agent_runs_down.sql`, which drops only this schema and refuses to run unless `AGENT_RUN_MIGRATION_DOWN=1`.

Status: applied on the phase 6 Postgres tests. Not a production retention policy.

```mermaid
erDiagram
  AGENT_RUN ||--o{ RUN_EVENT : records
  AGENT_RUN ||--o| SIDE_EFFECT : commits
  AGENT_RUN ||--o{ RUN_AUDIT : audits
  AGENT_RUN {
    string run_id PK
    string status
    int state_version
    string idempotency_principal
    string idempotency_key
    string action_digest
    string lease_token
    string initiator_user_id
  }
  RUN_EVENT {
    string run_id FK
    int seq
    string event_type
    string payload
  }
  SIDE_EFFECT {
    string side_effect_key PK
    string run_id FK
    string action_kind
    string action_digest
  }
  RUN_AUDIT {
    int audit_id PK
    string run_id FK
    string user_id
    string acl_decision
    string error_code
  }
```

## 6. Compose test topology

Purpose: the disposable project `coraium-phase6` in `app/infra/docker-compose.phase6.yml`. It is a test layout, not a production deployment.

Persistent: volume `coraium_phase6_pg` on Postgres. Ephemeral: Redis, Flagd, LiteLLM, API, and worker have no named volume. API data dir is a tmpfs because the image runs as uid 10001.

Ports: Postgres 54329, Redis 63799, Flagd 18016, LiteLLM mock 14000, API 18088. The worker publishes no host port. Port 8088 was left unused because a local kind control plane already binds it.

Redis is in the file so a closed Redis port can be shown not to block the ledger. The worker does not read it. LiteLLM is a labeled mock and is not on the authorization path. Ollama and vLLM are not services in this file.

Restart boundary that was verified: a new `PostgresRunStore` connection after a simulated process restart, in `test_run_survives_a_new_connection`. The Compose drill that stops the API container, approves, and reads the same run did not finish, because Docker could not replace the LiteLLM container. That drill stays unverified.

```mermaid
flowchart TB
  subgraph host [Host ports]
    P54329[Postgres 54329]
    R63799[Redis 63799 unused by the ledger]
    F18016[Flagd 18016]
    L14000[LiteLLM mock 14000]
    A18088[API 18088]
  end
  subgraph project [Compose project coraium-phase6]
    PG[(postgres 16 volume coraium_phase6_pg)]
    RD[redis 7]
    FG[flagd v0.11.1]
    LM[litellm mock config]
    API[api image coraium-phase6-api]
    WK[worker same image]
  end
  P54329 --> PG
  R63799 --> RD
  F18016 --> FG
  L14000 --> LM
  A18088 --> API
  API --> PG
  API --> FG
  WK --> PG
  WK --> FG
```

## Test traceability

| View | Edge or rule | Test | Evidence class |
| --- | --- | --- | --- |
| 1, 2 | Create, approve, one effect, audit | `test_happy_path_approves_once_and_audits` | memory |
| 1 | Hidden cross-principal read | `test_unknown_agent_action_and_hidden_reads` | memory |
| 2 | Self-approval, stale digest, reject | `test_self_approval_stale_digest_and_reject` | memory |
| 2 | Kill switch before create, approve, and insert | `test_kill_switch_blocks_create_approval_and_the_side_effect` | memory |
| 2 | Mock gateway text is not authorization | `test_mock_gateway_text_cannot_authorize_the_insert` | memory |
| 3 | Legal and illegal transitions, terminal immutability | `test_transition_table_matches_the_contract`, `test_illegal_and_terminal_saves_do_not_apply` | memory |
| 3 | Expiry cancels and does not insert | `test_expiry_cancels_without_a_side_effect` | memory |
| 3 | Deadline fails a queued run | `test_deadline_fails_a_queued_run_without_a_side_effect` | Postgres |
| 4 | Crash before proposal and around the insert, one row | `test_crash_before_and_after_the_side_effect_inserts_once` | Postgres |
| 4 | Two workers, stale lease rejected | `test_two_workers_fence_the_same_run` | Postgres |
| 4 | Duplicate delivery, Redis unused | `test_duplicate_delivery_keeps_one_row_and_redis_is_unused` | Postgres |
| 2, 6 | Approve while the worker is not polling, then one resume | `test_approval_while_the_worker_is_stopped_then_resumes_once` | Postgres |
| 6 | New database connection still sees the run | `test_run_survives_a_new_connection` | Postgres |
| 6 | Database down writes nothing | `test_unreachable_database_fails_closed` | Postgres |
| 1 | SSE order, replay, no other run's events | `test_sse_replays_in_order_without_another_run` | memory |
| 6 | Compose API restart after approval | not run to completion | NOT COMPLETED |

## Render check

Mermaid CLI `@mermaid-js/mermaid-cli` 11.4.2 is pinned in `tools/diagrams/tools.lock`. The CLI was not installed in this workspace (`tools/diagrams/node_modules` has no `mmdc`). These blocks were not rendered locally. GitHub preview on the pull request is the render check. Sequence labels do not use semicolons.
