# 05 — Reliability, security, observability and validation

**Status:** acceptance plan and evidence map, not a production compliance declaration.

## Risk register

| Risk | Consequence | Current mitigation / outstanding action |
| --- | --- | --- |
| Role/tenant ACL leak | Confidential data exposure | Retail ACL tests exist; future tenant isolation unproven. Add negative cross-tenant probes |
| Prompt-injection driven tool execution | Unauthorized write/exfiltration | Reviewer is read-only, one simulated DB effect with deterministic checks; sandbox and generic tool enforcement **not built** |
| Unapproved external model egress | Data leaves closed perimeter | Closed default; need recorded egress capture by deployment profile |
| Run redelivery and stale worker | Duplicated action | PostgreSQL lease fencing and unique local DB effect tested; remote effect semantics unresolved |
| Unavailable model/gateway | Slow/erroring answers | Explicit degraded path on marked proxy mock/provider failure; live Ollama failure drill pending |
| Missing durable audit / retention | Cannot investigate or meet lifecycle needs | Run ledger audit only for phase-6 flow; chat audit in memory; retention not implemented |
| Model saturation | Long tail latency and timeouts | CPU lab 5/10 successful; measure GPU/CPU workloads before SLO |
| Dependency failure in Flagd/DB | Denial or stalled work | Fail-closed paths; exercise actual deployed wiring |
| Lack of backup/restore proof | Irrecoverable loss | Define RPO/RTO and run restore drill before production |

## Proposed SLI/SLO framework (not committed targets)

| Surface | SLI | Numerator / denominator |
| --- | --- | --- |
| Chat availability | Grounded non-degraded completed chats / eligible attempts | Successful eligible requests / total eligible requests, report ACL denies separately |
| Chat latency | End-to-end time to completed result | Histogram by runtime/model/role; report **all** outcomes and timeout proportion |
| Streaming | Time-to-first-token | Successful eligible model streaming runs; report timeouts separately |
| Run completion | Accepted runs that reach a terminal status before deadline | Terminal runs / accepted runs within an observed window; separate cancelled |
| Approval latency | Approval accepted to committed local effect | Distribution of valid approvals; report pending and failed |
| Security | Forbidden data disclosures / attempted denied accesses | Explicit negative-test count; target zero violations, not proof of absence |
| Token efficiency | Input/output tokens per grounded answer | By model/route/agent, with cost assumptions |

**Draft targets already present in** [agent-runs](../agent-platform/agent-runs.md): 99% eventual terminal runs excluding caller cancel; approved-to-success under 30 seconds with healthy worker; duplicate local side-effect rows 0. They remain **unmeasured targets**, not historical SLO achievements.

## Failure test plan

1. Two workers compete for one lease; make old lease holder attempt a late write.
2. Crash before DB commit, after DB commit, after approval; restart API + worker with a persistent volume.
3. Disable Flagd, database, and gateway independently; verify each boundary and HTTP error mapping.
4. Try unauthorized actor, stale digest/version, expired approval, repeated idempotency key.
5. Insert adversarial KB content and prompt injection that requests privileged tool behavior.
6. Revoke a source document while cache/index is stale; test all retrieval modalities and citations.
7. Capture OTel correlation across API, ledger, worker, retrieval and gateway without secrets or sensitive payloads.
8. Benchmark long-tail latency at varied concurrency; preserve raw request counts, timeouts and successful-only statistics separately.

## Release gates

- **G0: documentation:** diagrams and claims linked to current implementation and explicit status.
- **G1: functional:** unit/contract tests pass, denied paths tested.
- **G2: local integration:** live configured services exercised, trace and evidence stored.
- **G3: failure tolerance:** recovery and fail-closed drills pass.
- **G4: capacity:** representative load, throughput, p95/p99 and resource/cost metrics.
- **G5: product security:** independent trust-boundary review, retention/backup/restore; additional compliance review for regulated data.

Reference reports: [phase-6 evidence](../agent-platform/phase-6-evidence.md), [load report](../quality/load-report.md), [quality docs](../quality/).
