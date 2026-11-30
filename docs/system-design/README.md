# Coraium Agent Platform — System Design

> **Document status:** architecture baseline, 2026-11-30. This section separates **implemented**, **verified**, **proposed**, and **unverified** claims. It is not a production deployment certification.

## Purpose and scope

A navigable System Design package for **Coraium Agent Platform**, with **RetailPartnerX** preserved as the implemented retail reference application. It complements—not replaces—the existing [agent-platform docs](../agent-platform/README.md), [Architecture Design Documents](../../architecture/), and [quality evidence](../quality/).

## Design workflow

| Phase | Artifact | Key question |
| --- | --- | --- |
| 1. Problem and scope | [01-requirements.md](01-requirements.md) | Why this platform; for whom; what is excluded? |
| 2. Quality attributes | [01-requirements.md](01-requirements.md) | Security, reliability, recovery, latency, audit: which wins on conflict? |
| 3. Capacity estimation | [02-capacity-model.md](02-capacity-model.md) | What are the workload assumptions and bottlenecks? |
| 4. Architecture | [03-architecture.md](03-architecture.md) | What exists, what is target state, and what are the boundaries? |
| 5. Critical flows | [04-critical-flows.md](04-critical-flows.md) | How do requests, approvals, failures and retries behave? |
| 6. Verification | [05-reliability-security-validation.md](05-reliability-security-validation.md) | What evidence would falsify each design claim? |
| 7. Evolution | [06-decisions-and-roadmap.md](06-decisions-and-roadmap.md) | Trade-offs, ADR links, sequence, gates |
| 8. Diagram conventions | [07-diagram-conventions.md](07-diagram-conventions.md) | Mermaid in MD, canonical Structurizr, AI-readable views |

## Source-of-truth hierarchy

1. **Implemented behavior:** source code + tests + migrations, pinned to a commit when doing a formal review.
2. **Measured behavior:** raw measurements / reproducible command, profile, hardware, timestamp and success denominator.
3. **Existing design:** [architecture/](../../architecture/), [phase-6-system-design](../agent-platform/phase-6-system-design.md), and [multi-domain proposal](../agent-platform/multi-domain-architecture.md).
4. **New analyses below:** explicitly tagged **ASSUMPTION / TARGET / PROPOSAL**, not observed production numbers.

Do not manually edit generated images under `architecture/diagrams/`; see [diagram build instructions](../infra/diagrams/DIAGRAMS.md).

## Baseline at document creation

- **Implemented reference:** RetailPartnerX LangGraph GraphRAG, role-scoped retrieval and citations.
- **Implemented with limited test evidence:** in-process ADK read-only engineering-policy reviewer on MOCK; PostgreSQL lease-based worker/ledger for **one simulated policy acknowledgement**.
- **Optional / partial verification:** LiteLLM desktop proxy with mock aliases, Flagd controls, Keycloak/Go BFF, secrets stack.
- **Not verified / planned:** live ADK model tool calls, A2A, general external tool execution, healthcare deployments, vLLM GPU runtime, multi-tenant isolation at enterprise scale and production SLOs.

See [capability map](../agent-platform/capabilities.md), [phase-6 evidence](../agent-platform/phase-6-evidence.md) and [load report](../quality/load-report.md). None of the proposed diagrams should be interpreted as deployed services.

## Next review gates

1. Reconcile each architectural edge with runtime/config/test evidence.
2. Run a completed Postgres API + worker restart recovery drill and capture logs.
3. Measure concurrent API, retrieval and model workloads independently.
4. Verify authentication, identity propagation and tool permission enforcement at every boundary.
5. Record cost and capacity assumptions for a **specific** deployment scenario before sizing Kubernetes nodes or GPUs.
