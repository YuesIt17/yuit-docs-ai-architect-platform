# Journey: admission and durable runs

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

Two mechanisms. Do not collapse them.

## Admission (every invoke)

`POST /v1/agents/{agent_id}/invoke` calls `invoke_agent`, which forces `agent_id` from the path and calls `ChatService.handle`. `require_agent` uses `AgentRegistry`. Failures include `AgentNotFoundError`, `AgentRoleDeniedError`, `AgentKillSwitchError`, and `AgentRuntimeUnsupportedError`. The HTTP mapping is `http_from_registry`.

Product agents use fixed entrypoint strings on the registry (`APPROVED_ENTERPRISE_ENTRYPOINT` and the siblings). `runtime.py` refuses to import an entrypoint taken from user text.

Flag evaluation fails closed for a new run when Flagd is unreachable, in the unit tests described in the roadmap. Live Flagd is a separate evidence row.

## Durable execution (the ledger)

`POST /v1/agent-runs` is `kp/api/agent_runs.py`. `RunService.create` writes a run. Status edges are `TRANSITIONS` in `kp/runs/models.py`:

`queued` → `running` → `waiting_approval` → `resuming` → `succeeded`, `failed`, or `cancelled`, plus the read-only shortcut `running` → `succeeded`.

`assert_transition` raises `IllegalTransition` otherwise. Approval requires `compliance_officer` and a matching action digest (`RunService.approve`). The demo side effect is `record_demo_policy_acknowledgement`. The supplier review action does not insert that side-effect row (ADR-019).

The worker `claim` in `kp/runs/postgres.py` takes a lease. A compare-and-swap checks the lease token. An expired lease can be claimed again. That is fencing against a stale worker, in the Postgres implementation. The memory backend is what most unit tests use. Postgres tests are `tests/test_agent_runs_postgres.py` and run when a DSN is configured.

Phase 6 evidence: memory tests and a Postgres integration covered crash redelivery and a unique side-effect row. The Compose restart drill in that write-up did not finish. This is not exactly-once for effects outside the ledger.

## Failure and recovery

| Case | What the code does | What not to do |
| --- | --- | --- |
| Wrong approver or self-approve | Denial. Run stays waiting or fails the policy check | Do not edit the digest |
| Expired lease | Another worker may claim | Do not delete side-effect rows |
| Kill switch | New work stops | Do not mark the run succeeded by hand |
| Duplicate create key | Same run id where the service defines idempotency | Read `RunService.create` before assuming every route is idempotent |

## Exercise

List the pairs in `TRANSITIONS` from memory, then open `models.py` and check. One pair exists so a read-only review can finish without approval. Name it after you look.
