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
| Human review | Approved actor sees exact candidate and digest | Expired/changed/replayed approval rejected | Phase 6 run/approval |
| Isolated patch proposal | Bounded patch against synthetic fixture; separate artifact | Path traversal, unauthorized network/write and unsafe commands denied | Phase 6 plus separately verified isolation |
| Worker recovery | Resume after simulated worker crash with intact audit | Duplicate side effect blocked by idempotency key | Phase 6 durable jobs |
| Tool interoperability | One authorized read-only MCP source | Scope denial, timeout, malformed content, injected tool response | Phase 8 |
| Cross-system agent call | Actual separate runtime and A2A task/Agent Card | Cross-tenant access denial and failed task propagation | Phases 5 and 8 |
| Review feedback loop | Redacted trace becomes regression case | Secret/PII never exported to public fixtures | Phase 7 |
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
