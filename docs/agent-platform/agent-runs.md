# Durable agent runs

One simulated acknowledgement, stored in a platform ledger. This is not a general human-in-the-loop product, and it does not resume an ADK or LangGraph model turn. Decision: [ADR-015](../../architecture/adr/ADR-015-durable-agent-runs-and-approval.md). Design views: [phase-6-system-design.md](./phase-6-system-design.md). Evidence: [phase-6-evidence.md](./phase-6-evidence.md).

`run_id` is the ledger id. `request_id` is one HTTP request. `session_id` is an optional client correlation field. It is not a LangGraph thread and not an ADK session.

The only action is `record_demo_policy_acknowledgement` on `engineering-policy-reviewer`. The worker reads the synthetic policy fixtures through `search_policy`. Fixture text is untrusted and cannot change the action kind, the role, or the digest. A LiteLLM mock or failover string is not approval evidence.

Default `AGENT_RUNS_BACKEND=memory`, so current tests and demo startup do not need Postgres. `AGENT_RUNS_BACKEND=postgres` selects schema `agent_platform`. Ingestion stays on `/v1/jobs` and Celery task `kp.ingest_documents`. Redis is not on this path.

## States

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running: workerClaim
  queued --> cancelled: cancel
  queued --> failed: deadlineOrRetries
  running --> waiting_approval: proposalCommitted
  running --> failed: retriesExhausted
  running --> cancelled: cancelBeforeEffect
  waiting_approval --> resuming: humanApprove
  waiting_approval --> cancelled: rejectExpireOrCancel
  resuming --> succeeded: sideEffectCommitted
  resuming --> failed: recheckDeniedOrRetries
  resuming --> cancelled: cancelBeforeEffect
  succeeded --> [*]
  failed --> [*]
  cancelled --> [*]
```

Terminal rows are immutable. A claim uses compare-and-swap on `state_version` and `lease_token`. The side-effect insert and the `resuming` to `succeeded` update commit in one transaction. `side_effect_key` is unique.

## Who can call it

| Call | Who | Otherwise |
| --- | --- | --- |
| `POST /v1/agent-runs` | `category_manager` or `compliance_officer` | 403, or 503 when the kill switch or `agent_enabled` blocks the agent |
| Approve | `compliance_officer` who is not the initiator | 403. A manager cannot approve. Self-approval is denied |
| Reject | same approver rule | `reason_code` is `not_approved`, `out_of_scope`, or `insufficient_evidence` |
| GET and events | owner or `compliance_officer` | 404. There is no list endpoint |

`Idempotency-Key` is scoped to the initiating user. The same key and the same digest return the existing run (`200`). A different digest is `409`. Another user may reuse the key string.

## API

Demo tokens are the local bearer names (`manager`, `compliance`). Create returns `202` for a new run.

```powershell
$H = @{ Authorization = "Bearer manager"; "Idempotency-Key" = [guid]::NewGuid().ToString("N") }
$created = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8080/v1/agent-runs -Headers $H -ContentType "application/json" -Body '{"agent_id":"engineering-policy-reviewer","action_kind":"record_demo_policy_acknowledgement","policy_query":"Does this specification comply if it adds a direct Gemini client?"}'
$run = Invoke-RestMethod -Uri ("http://127.0.0.1:8080/v1/agent-runs/" + $created.run_id) -Headers @{ Authorization = "Bearer manager" }
$body = @{ expected_version = $run.state_version; action_digest = $run.action_digest } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri ("http://127.0.0.1:8080/v1/agent-runs/" + $run.run_id + "/approve") -Headers @{ Authorization = "Bearer compliance" } -ContentType "application/json" -Body $body
```

Reject and cancel use the same `expected_version` and `action_digest`. Stale digest or version is `409`. An expired approval cancels the run and writes no side effect.

`GET /v1/agent-runs/{run_id}/events` is SSE. Events have per-run sequence ids. Send `Last-Event-ID` to replay. The stream also emits a heartbeat. Ordinary GET polling remains valid. Durable audit rows live in the ledger. A sanitized in-memory row is also appended so `GET /v1/audit` still shows the call. Chat audit stays in memory.

The public proposal forces `evidence_grounded` false and does not include fixture text.

## Recovery

Run the worker as `python -m kp.runs.worker` with `AGENT_RUNS_BACKEND=postgres` and `POSTGRES_DSN`.

1. If the worker stops before the proposal commits, the lease expires and another claim continues the same run.
2. If it stops after the proposal and before the side-effect commit, approval still waits. After approval, a new claim retries the insert. The unique key keeps a single row.
3. Stop the worker, approve while it is idle, then start it. The run moves `waiting_approval` to `resuming` to `succeeded` only after the recheck.
4. Immediately before the insert the worker rechecks role, Flagd, the tool allowlist, the digest, the manifest version, and expiry. A kill switch at that point fails the run and does not insert.
5. Cancellation stops a future side effect. It does not cancel an in-flight ADK or LangGraph turn. Those runtimes are not executing this action.

The down script is `app/backend/kp/runs/migrations/001_agent_runs_down.sql`. It refuses to run unless `AGENT_RUN_MIGRATION_DOWN=1`. It drops only schema `agent_platform`.

## Retention and draft SLIs

Ledger and audit rows stay until that down script runs. There is no automatic purge. Do not treat the in-memory chat audit as durable.

These targets are unmeasured. No p95 was recorded for this API.

| Signal | Draft target | Measured |
| --- | --- | --- |
| Accepted runs that reach a terminal state | 99% excluding caller cancel | not measured |
| Time from approval to `succeeded` with a healthy worker | under 30 seconds | not measured |
| Duplicate side-effect rows for one run | 0 | 0 in the Postgres crash and fence tests |
| Unauthorized reads that return the run | 0 (404) | covered by memory tests, not a production probe |
