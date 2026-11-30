# Agent platform ops runbook (Phase 7)

Safe recovery only. **Never** bypass authorization, never replay a committed side effect, never paste prompts or approval payloads into tickets.

Related: [SRE.md](../infra/sre/SRE.md), [agent-runs.md](./agent-runs.md), [operational-visibility.md](./operational-visibility.md).

## 1. Gateway outage

**Detect:** `agent_gateway_probes_total{result="unavailable"}` rising; sync invokes with `outcome=degraded` / empty citations; LiteLLM `/health` or Ollama `/v1/models` failing.

**Diagnose:** Check Compose/K8s gateway and upstream; confirm kill-switch is off; inspect Tempo spans with `error_category=gateway_unavailable`.

**Recover:** Restore gateway; allow durable runs to retry within `max_attempts`. Do **not** force-succeed a run or invent citations.

**Escalate:** If retries exhaust (`retry_exhausted`), open an incident with run_ids and probe results only.

**Evidence:** Unit drill — worker probe raises `GatewayUnavailable` → `agent_run_retry` span (`tests/test_phase7_telemetry.py`). Live Compose drill: record in phase-7-evidence when available.

## 2. Denied approval

**Detect:** Run stays `waiting_approval` or fails `policy_denied` when approver is wrong role/self-approve.

**Diagnose:** Compare initiator vs approver; verify action digest unchanged; check audit row decision.

**Recover:** Have a different principal with `compliance_officer` approve the **same** digest, or cancel and create a new run. Do not edit the digest or side-effect row by hand.

**Escalate:** Repeated self-approve attempts → security review.

## 3. Stuck or expired lease

**Detect:** Run `running`/`resuming` with expired `lease_expires_at`; worker not advancing; Tempo `lease_lost`.

**Diagnose:** Confirm only one worker holds the lease token; check for crashed worker mid-commit; review fencing tests in `tests/test_agent_runs*.py`.

**Recover:** Wait for lease TTL so another worker can claim; restart worker process. Do **not** delete `agent_run_side_effects` rows or insert a success outcome manually.

**Escalate:** Suspected split-brain after clock skew — stop workers, capture DB rows, then restart one worker.

## Drill log template

| Field | Value |
| --- | --- |
| Date | |
| Mode | MOCK / LIVE |
| Scenario | gateway outage / denied approval / expired lease |
| Detection signal | |
| Root cause | |
| Safe recovery steps | |
| Side effects replayed? | must be **no** |
