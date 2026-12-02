---
name: incident-triage
description: >-
  Produces a read-only incident note from Coraium runbooks and available
  evidence. Use when diagnosing a failed run, consumer, or gateway. Never
  executes destructive remediation.
---

# Incident triage

Follow [ops-runbook.md](../../../docs/agent-platform/ops-runbook.md) and [incident.md](../../../docs/agent-platform/engineering/operations/incident.md). Streaming recovery notes: [streaming-runbook.md](../../../docs/agent-platform/streaming-runbook.md).

## Procedure

1. Severity, impact, and a timeline from evidence you actually have.
2. Hypotheses, each marked as such.
3. Read-only checks: run status, lease fields, outbox quarantine rows, gateway probe metric names from the runbook. Do not run them if they need production credentials.
4. Propose mitigation. Wait for the human.
5. After recovery, say how it was verified. Blameless follow-up. No drive-by blame.

## Stop

Do not delete side-effect rows, force a run to succeeded, or drop a Kafka topic. Do not paste prompts into the note.

## Example

A consumer lag report: cite `Consumer.handle_one` and the quarantine helper. Propose replay from the outbox. Do not execute it.
