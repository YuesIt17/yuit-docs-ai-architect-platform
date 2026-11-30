# 01 — Problem, scope, requirements and architecture drivers

**Status:** analytical baseline; quality targets below are **proposed**, not measured or accepted SLOs.

## Problem

Build a reusable, secure, self-hosted platform for registering and invoking domain-aware AI agents, with controlled access to knowledge, model services, observability and—in tightly scoped workflows—human approval. The existing implementation is the **RetailPartnerX** retail knowledge reference; **Coraium** is the reusable platform brand.

## Stakeholders and use cases

| Stakeholder | Current evidence | Desired outcome |
| --- | --- | --- |
| Retail employee / compliance officer | LangGraph GraphRAG with role-scoped retrieval | Grounded, cited, authorized knowledge answer |
| Platform developer | Manifest/registry and local deployment profiles | Reuse agent contracts, test changes with MOCK |
| Engineering reviewer | One in-process ADK read-only reviewer, MOCK-tested | Policy review with explicit uncertainty, no write privilege |
| Initiator / distinct approver | Single simulated acknowledgement workflow using Postgres ledger | Recoverable, role-separated and version-bound approval |
| Operators / security | OTel/LGTM, K8s policy and security tests | Diagnose failures, deny unauthorized data and tool access |

## In scope (baseline)

- Authenticated API surface and role-based admission where configured.
- Retail GraphRAG, source/ACL filtering, PostgreSQL checkpoints, Neo4j/Qdrant/MinIO data roles.
- Agent registry and bounded runtime selection; optional model gateway and feature flags.
- One **simulated** durable agent run action with PostgreSQL lease, idempotency, approval and audit.

## Explicitly not in scope of existing implementation

- A2A between independently deployed services; generalized durable workflows; checkpoint portability between LangGraph and ADK; arbitrary tool/action execution; production-grade tenant isolation or clinical/regulated patient flows.
- Production-scale reliability and GPU-serving claims unsupported by the lab evidence.

## Functional requirements

| ID | Requirement | Status / proof |
| --- | --- | --- |
| FR-01 | Answer retail questions from permitted KB with citations | Existing GraphRAG; validate per-user ACL tests |
| FR-02 | Declare, enumerate and admit permitted agents | Manifest/registry; some runtime bindings remain declarative |
| FR-03 | Route model requests to approved local backend or optional gateway | Direct path exists; proxy MOCK aliases verified; live primary and external egress unverified |
| FR-04 | Deny disabled agents at admission | Flagd/in-memory unit tests; live end-to-end needs recheck |
| FR-05 | Create/retrieve and approve one simulated ledger action | Postgres tests passed; full Compose API restart drill incomplete |
| FR-06 | Cross-runtime delegation via A2A | **PROPOSAL**, not deployed |

## Quality attribute scenarios (candidate design targets)

| ID | Stimulus / environment | Expected response | Acceptance proof |
| --- | --- | --- | --- |
| SEC-01 | User requests another role's source / run | Deny without exposing protected content or run metadata | Negative API and retrieval tests + trace redaction review |
| SEC-02 | Tool/agent is disabled after submission, before effect | Re-evaluate at effect boundary and deny | Kill-switch test on live Postgres and Flagd |
| REL-01 | Worker crashes before local DB side effect | Expired lease reclaimed, unique effect applied at most once in DB | Dual-worker/fencing/crash/restart test |
| REL-02 | Model provider unavailable | Honest degraded result; no invented citations | Failure injection on actual configured route |
| PERF-01 | Defined reference workload at planned concurrency | Latency/error limits **to be agreed**, separately by read, retrieval, inference, and approval | Repeatable load benchmark with p50/p95/p99 and errors |
| OPS-01 | Incident occurs across API, agent, gateway, data store | Correlate request/run IDs and identify failed boundary | End-to-end trace and runbook drill |
| PRIV-01 | Personal or regulated data appears in future product | Do not reuse retail defaults; establish classification/consent/retention/legal gate first | Security/privacy architecture review |

## Constraints, open decisions

- **Closed perimeter default:** no implicit SaaS model egress.
- Hardware reproducibility on CPU-only local environment; self-hosted GPU path is design-only unless tested.
- Keep existing LangGraph retail reference intact; select frameworks **per agent**, not as fixed domain rules.
- Which tenant model, workload envelope, budget, region, data sensitivity and legal requirements are required for first **production** deployment? **Open**.
- Approval and exact-once guarantees apply to the current PostgreSQL transaction only, **not** arbitrary external APIs.

Sources: [roadmap](../agent-platform/roadmap.md), [capabilities](../agent-platform/capabilities.md), [multi-domain architecture](../agent-platform/multi-domain-architecture.md).
