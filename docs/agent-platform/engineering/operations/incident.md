# Incident checklist

Use with [ops-runbook.md](../../ops-runbook.md). This page adds the handoff. It does not add commands that delete data.

An agent may draft sections 1–4 from evidence already in the repo or pasted by the human. It stops before section 5.

## 1. Severity and impact

Who cannot do what. Chat ACL, a single run, or the optional streaming path. Do not call the optional path an outage of the default ingest when `STREAMING_KNOWLEDGE` is off.

## 2. Timeline

Timestamps and sources. "Unknown" is acceptable. Do not fill gaps with a plausible clock.

## 3. Hypotheses

Each one marked as a hypothesis. Examples that match the code, still not a diagnosis until evidence picks one:

- Relay published and crashed before `mark_published` (`Relay.run_once`).
- Consumer returned `quarantine` or `crashed` (`Consumer.handle_one`).
- Lease lost (`claim` / `_check_cas`).
- Gateway probe unavailable (ops runbook section 1).

## 4. Read-only diagnostics to propose

Name the file and the field. Do not run them against a shared database unless the human already opened a read-only session and asked. No `DROP`, no topic deletion, no forced `succeeded`.

## 5. Mitigation

Human approval required. Prefer the recovery already written in the ops or streaming runbook: let a lease expire, let the consumer drain, restore the gateway, cancel and recreate a run. Do not replay a committed side effect.

## 6. Verification and follow-up

What command showed recovery. What remains not verified. Blameless note: what the system allowed, not who to blame. File a backlog row if the drill is still open.

## Acceptance

A handoff the founder can execute or reject. The agent has not changed production state.
