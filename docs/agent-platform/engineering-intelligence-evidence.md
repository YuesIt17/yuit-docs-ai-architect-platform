# Engineering Intelligence — Acceptance and Evidence Ledger

> **Planning template — no tests or runtime integrations claimed by this document.** Fill observed results only after executing a reproducible command or inspection against a recorded commit and environment.

## Evidence vocabulary

The project-wide capability map uses **`planned`, `implemented`, `verified`, and `optional`**. For a finer-grained engineering evidence ledger, use these stages without silently changing project-wide status:

| Evidence stage | Meaning | Maps to capability map |
| --- | --- | --- |
| `PLANNED` | Intention only; no implementation | planned |
| `DESIGN_ONLY` | ADR, schema or mockup, no executable integration | planned |
| `CONFIGURED` | Code/config path exists, but has not been demonstrated in a real integration | implemented if functional code exists; otherwise planned |
| `IMPLEMENTED` | Executable feature exists, no recorded passing verification yet | implemented |
| `MOCK_TESTED` | Passing deterministic unit/contract test with mock/fake provider | implemented; not automatically verified live |
| `RUNTIME_VERIFIED` | Reproducible real service/provider run with recorded versions/commands/results | verified (only for tested environment/scope) |
| `LOAD_TESTED` | Reproducible load run with hardware, workload, errors and p50/p95 data | verified for measured scale only |

`BLOCKED` is an **execution result**, not a feature status. `RUNTIME_VERIFIED` or `LOAD_TESTED` does not mean production-ready, secure-by-default, compliant or highly available. If an existing record already uses a different definition, preserve it and explain the mapping.

## Record format — one row or section per capability

| Field | Record |
| --- | --- |
| Capability / milestone | TBD |
| Git commit, branch, version | TBD |
| Owner / reviewer | TBD |
| ADR and architecture link | TBD |
| Module and manifest links | TBD |
| Test category | mock / contract / live integration / recovery / security / load |
| Exact command and environment | TBD (OS, Python/runtime version, containers, model/provider, CPU/RAM) |
| Evidence stage and result | PLANNED; not executed |
| Positive acceptance cases | TBD |
| Negative / unauthorized / outage / prompt-injection cases | TBD |
| Data provenance and fixture version | TBD; synthetic data only |
| Observed metrics | TBD; no inferred numbers |
| Sanitized trace/audit/evaluation artifacts | TBD |
| Access/sandbox/egress assumptions | TBD |
| Limits / blocked items / next proof | TBD |

## Acceptance scenario matrix (future targets)

| Scenario | Positive proof | Negative or failure proof | Gating dependencies |
| --- | --- | --- | --- |
| Read-only request intake and context | Authenticated request, scoped retrieval, cited revision | Unauthorized document and injected instructions cannot acquire tools | Phase 4 policy + fixture |
| Structured specification | Schema-valid spec with testable criteria and provenance | Missing evidence yields uncertainty, not invented requirements | Phase 5 optional ADK |
| Deterministic AutoReview | Stable rule violations with file/line/artifact references | No silent override of rule failure by LLM | Phase 7 eval gate |
| Human review | Compliance officer approves a simulated acknowledgement bound to digest and version. Self-approval and stale digest are denied in memory tests | Expired, changed, and replayed approvals do not insert a side effect | Phase 6 ledger. Isolated patch review is still planned |
| Isolated patch proposal | Not implemented | Path traversal and workspace isolation are not tested | Still planned. The acknowledgement ledger is not a patch workspace |
| Worker recovery | Postgres integration redelivered a crashed attempt and kept one side-effect row | A second worker lost the lease fence and did not insert twice | Phase 6. The 2026-11-29 Compose restart drill did not finish |
| Tool interoperability | MCP Streamable HTTP `lookup_knowledge`, default off | Denied role, forged token, replay, closed port, injection fixture returns the rule not the injected sentence | Phase 8 protocol tests. See [phase-8-evidence.md](./phase-8-evidence.md) |
| Cross-system agent call | Separate ADK and LangGraph processes, A2A card and task | Unsupported tenant context is denied. Full cross-tenant isolation is NOT_VERIFIED | Phase 8. MOCK model, not live tool choice |
| Review feedback loop | Redacted trace becomes regression case | Secret/PII never exported to public fixtures | Phase 7 MOCK demo: `evals.feedback_cli` + ADK golden case (see [phase-7-evidence.md](./phase-7-evidence.md)); Engineering Intelligence AutoReview still planned |
| Concurrency and resilience | Recorded load, p50/p95, saturation and recovery | Backpressure, rate limit and kill switch behavior tested | Later |

## Suggested fixture boundaries

Use a **fictional mini-repository** with a deliberately small REST API, local issue descriptions, policy markdown, ADR, deterministic test suite and explicitly synthetic identities. Keep it outside production repositories and ensure its sample documents are permissibly licensed and entirely original. Do not use live user tokens or imported work materials.

## How to close a milestone

1. Link the exact source changes and ADR or concise rationale.
2. Record commands, input fixture, outputs and **failure/negative tests**.
3. Mark mock versus live and actual provider/perimeter; avoid using `MOCK_TESTED` as a stand-in for live inference.
4. Attach sanitized trace, audit and evaluation links with no secrets or private content.
5. State unsupported cases, operational/security limitations and follow-up before updating capability status.

Related: [Engineering Intelligence scenario](./engineering-intelligence.md), [roadmap](./roadmap.md), [capability map](./capabilities.md).
