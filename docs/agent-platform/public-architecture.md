# Coraium Agent Platform — Public Architecture Views

> **Logical views, not an inventory of every running service.** Implemented reference agents: RetailPartnerX GraphRAG on LangGraph, an in-process Google ADK engineering-policy reviewer, and `supplier-policy-evidence-reviewer`. Phase 8 proves MCP Streamable HTTP and one A2A 1.0 JSON-RPC task on synthetic fixtures with a MOCK model. Most domain agents remain **planned**. Live model tool-calling is not verified. Do not manually edit generated Structurizr/C4 output under `architecture/diagrams/`.

For a separately labeled cloud deployment proposal, see [target cloud architecture — Cloudflare + AWS](target-cloud-architecture.md). It does not change the evidence state of the existing reference agents.

## View 1 — Platform overview

```mermaid
flowchart TB
  Client["Web / API clients"] --> Admission["Authentication, tenant, request admission"]
  Admission --> Registry["Agent Registry + runtime dispatcher"]
  Registry --> LG["LangGraph service (existing)"]
  Registry --> ADK["Google ADK reviewer (same API process)"]
  LG --> Auth["Scoped tools, retrieval authorization"]
  ADK --> Auth
  LG --> Gateway["Model access / optional LiteLLM gateway"]
  ADK --> Gateway
  Gateway --> Local["Local Ollama; optional vLLM"]
  LG --> State["Runtime-specific session checkpoints"]
  ADK --> State
  LG -. "A2A delegation (planned)" .-> ADK
  ADK -. "A2A evidence lookup (planned)" .-> LG
  Auth --> Audit["OTel traces, audit, evaluations"]
  Gateway --> Audit
```

No checkpoint/state migration is implied by the shared dispatcher or A2A connections. Admission and tool boundaries must independently enforce permission checks.

## View 2 — Domain map

```mermaid
flowchart LR
  Platform["Coraium Agent Platform"]
  Platform --> Domain["Domain Intelligence (LangGraph preferred)"]
  Platform --> Gov["Engineering & Governance (ADK preferred, planned)"]
  Domain --> Retail["Retail GraphRAG (existing)"]
  Domain --> Health["Health Evidence (planned)"]
  Domain --> Nutrition["Nutrition (planned)"]
  Domain --> Fitness["Fitness (planned)"]
  Gov --> Sec["DevSecOps Review (planned)"]
  Gov --> Comp["Compliance (planned)"]
  Gov --> Approval["Approval Coordination (planned)"]
  Gov --> Policy["Policy Research (planned)"]
  Domain <-. "A2A (planned; when justified)" .-> Gov
```

The track-to-runtime match is a **starting specialization, not a framework or security lock**. Approvals and formal policy decisions require trusted backends outside LLM discretion.

## View 3 — First reference interoperability sequence

```mermaid
sequenceDiagram
  actor Engineer
  participant API as Coraium API / Identity
  participant ADK as ADK supplier reviewer (Phase 8, MOCK)
  participant A2A as A2A 1.0 JSON-RPC (Phase 8)
  participant LG as LangGraph supplier-evidence graph (fixtures)
  participant KB as ACL-aware Knowledge Stores
  Engineer->>API: Review supplier integration (read-only)
  API->>ADK: Authorized review context
  ADK->>A2A: Discover Agent Card / delegate scoped evidence lookup
  A2A->>LG: A2A task + delegated identity + deadline
  LG->>KB: Permission-filtered policy retrieval
  KB-->>LG: Cited policy evidence
  LG-->>A2A: Task result + citations / provenance
  A2A-->>ADK: Scoped results or explicit failure
  ADK-->>API: Findings, uncertainty, audit references
  API-->>Engineer: Review only - no automatic configuration write
```

Phase 8 records that proof for synthetic supplier fixtures: separate processes, an Agent Card, task id, status, artifact, denial, timeout, and cancel. The LangGraph participant is `kp.interop.retail_graph`, not the Neo4j GraphRAG chat graph. Trace correlation is the echoed `traceparent` / `x-trace-id`, not a live Grafana trace. Health-data isolation is not demonstrated. See [phase-8-evidence.md](./phase-8-evidence.md).

Phase 9 adds an optional knowledge path (`STREAMING_KNOWLEDGE` default off): a Postgres head and outbox, then a bounded consumer that updates one document. Phase 10 keeps one supplier-policy version on that consumer and does not add Debezium, Apicurio, or Flink. Phase 11 opens one MOCK read-only review for that version on the in-memory bus. It does not change policy acknowledgement. Phase 12 keeps Kafka on one KRaft node. A later recheck started that broker and restored one idle Postgres dump in 1648.1 ms, which is not an RTO guarantee. The path is at-least-once, not exactly-once, not HA, and not production-ready. The streaming worker attaches the Phase 11 review when `KAFKA_BOOTSTRAP_SERVERS` is set. That live path was not started in the productization change. See [phase-9-evidence.md](./phase-9-evidence.md), [phase-10-evidence.md](./phase-10-evidence.md), [phase-11-evidence.md](./phase-11-evidence.md), [phase-12-evidence.md](./phase-12-evidence.md), and [productization-evidence.md](./productization-evidence.md).

## View 4 — Product surfaces

```mermaid
flowchart TB
  Core["Reusable Coraium Agent Platform"]
  Core --> Personal["Personal wellness (synthetic, non-clinical)"]
  Core --> Enterprise["Enterprise evidence (synthetic)"]
  Personal --> Food["Nutrition and fitness (in-process)"]
  Personal --> Wellness["Health evidence (allowlisted public pages, not re-fetched)"]
  Enterprise --> Retail["RetailPartnerX (working reference)"]
  Enterprise --> Eng["Synthetic SDLC review (patch text only)"]
  Enterprise -. "Regulated healthcare only after explicit assessment" .-> HCare["Healthcare use cases (future)"]
```

## View 5 — Engineering Intelligence reference workflow (planned)

```mermaid
flowchart LR
  Request["Synthetic engineering requirement"] --> Context["Authorized knowledge retrieval"]
  Context --> Spec["Structured specification"]
  Spec --> Checks["Deterministic review"]
  Checks --> Gate{"Human approval + action digest"}
  Gate -- "reject / expire" --> Denied["Denied / revision requested"]
  Gate -- "approve (future)" --> Workspace["Isolated synthetic workspace"]
  Workspace --> Patch["Candidate patch artifact"]
  Patch --> Test["Allowlisted tests + review"]
  Test --> Report["Sanitized evidence / eval report"]
  Checks --> Report
```

**All nodes represent intended steps, not deployed functionality.** Code writing requires separately verified filesystem/network isolation, scoped human approval, idempotent action handling and no automatic production deployment. The first slice is read-only retrieval → structured specification → deterministic checks → report. See [Engineering Intelligence reference](./engineering-intelligence.md).

For implementation states, limits, privacy/health-safety gates, and sequencing, read [multi-domain architecture](./multi-domain-architecture.md) and [capability map](./capabilities.md).
