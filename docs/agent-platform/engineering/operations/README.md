# Continuous engineering operations

Checklists for a person, plus an agent that can read and propose. Not a scheduler and not an on-call service. The human founder approves remediation, dependency bumps, and release.

Existing runbooks stay in force:

- [ops-runbook.md](../../ops-runbook.md) for gateway, approval, and lease symptoms
- [streaming-runbook.md](../../streaming-runbook.md) for the optional outbox
- [interop-runbook.md](../../interop-runbook.md) for MCP and A2A
- [release-candidate.md](../../release-candidate.md) for the unpublished client
- [docs/infra/sre/SRE.md](../../../infra/sre/SRE.md) and [docs/infra/sec-ops/sec-ops.md](../../../infra/sec-ops/sec-ops.md)

| Checklist | When |
| --- | --- |
| [maintenance.md](maintenance.md) | Daily or when someone asks for status |
| [dependency-review.md](dependency-review.md) | Weekly or before a lockfile change |
| [release.md](release.md) | Before any tag or publish |
| [incident.md](incident.md) | When a run, consumer, or gateway is failing |
| [backlog.md](backlog.md) | Known gaps already recorded in evidence |
| [scenario-2026-12-02.md](scenario-2026-12-02.md) | A labeled simulation, not an incident that happened |

Destructive commands, cluster applies, and secret reads stay with the human. See [permissions](../harness/permissions.md).
