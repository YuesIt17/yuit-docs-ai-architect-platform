# 03 — System context, logical containers and trust boundaries

**Status:** diagram A describes the **existing reference topology at a logical level**; diagram B is a **target-state proposal**. Diagrams are not runtime evidence or auto-generated deployment inventories.

## A. Existing reference: bounded capabilities

```mermaid
flowchart LR
    User["Retail user / reviewer"] --> UI["React UI / API client"]
    UI --> BFF["Optional Go BFF + Keycloak"]
    UI --> API["FastAPI"]
    BFF --> API
    API --> ACL["Role admission / retrieval ACL"]
    API --> REG["In-process manifest registry"]
    API --> LG["LangGraph retail GraphRAG"]
    API --> ADK["In-process ADK read-only reviewer\nMOCK-unit-tested"]
    LG --> QD[("Qdrant vectors")]
    LG --> N4[("Neo4j graph")]
    LG --> OBJ[("MinIO documents")]
    LG --> PG[("PostgreSQL checkpoints")]
    LG --> CLIENT["LLM client"]
    ADK --> CLIENT
    CLIENT --> LOC["MOCK / Ollama / vLLM profile"]
    CLIENT -. "Optional gateway" .-> LITE["LiteLLM proxy"]
    API --> LEDGER["Phase-6 agent-run API"]
    LEDGER --> RUNPG[("PostgreSQL run ledger\nwhen enabled")]
    WORKER["Lease worker\n1 simulated effect"] --> RUNPG
    WORKER --> FLAG["Flagd / feature flags"]
    API --> OTEL["OpenTelemetry / LGTM"]
```

**Diagram semantics:** some edges are profile-dependent. In particular vLLM is **configuration-only** on the documented CPU host, LiteLLM local mock aliases were checked but live primary inference was not, the ADK live model tool-call path has not been verified, and the run ledger defaults to memory unless PostgreSQL backend is enabled. This is not a claim that all components run simultaneously.

### Control plane vs data plane (analytical classification)

- **Control/admission:** manifest registry, feature flags, agent selection, actor/role checks, model route configuration.
- **Execution/data:** GraphRAG retrieval, model inference, scoped tools, knowledge stores, run worker.
- **State/evidence:** LangGraph checkpoints; distinct PostgreSQL `agent_platform` run ledger, event rows, audit; OTel and evaluation reports.

There is **no evidence of a separately deployed generic control-plane service**. Classification is conceptual, not physical.

## B. Future cross-runtime boundary (PROPOSED, not implemented)

```mermaid
flowchart LR
    Client["Authenticated clients"] --> Adm["Identity + tenant + consent admission"]
    Adm --> Registry["Manifest registry / dispatch"]
    Registry --> LG["LangGraph runtime adapter"]
    Registry --> ADK["ADK runtime adapter"]
    LG --> Guard["Policy-enforced scoped tools"]
    ADK --> Guard
    LG --> Model["Approved model gateway"]
    ADK --> Model
    Guard --> Data[("Tenant-bound data stores")]
    Registry --> Runs[("Durable run ledger")]
    Registry --> Audit["Auditable events / traces"]
    ADK -. "A2A scoped delegation; planned" .-> LG
```

**Trust boundaries requiring evidence before launch:**

1. **Client → API:** verified identity, session tokens, rate limits and authorization.
2. **API → agent runtime:** agent manifest is data; runtime entrypoint and tool policy require enforced allowlists.
3. **Runtime → knowledge:** user/tenant/document ACLs must be applied at retrieval and cache boundaries.
4. **Runtime → tool/action:** server-side policy/consent and versioned approval; never grant writes on LLM text alone.
5. **Runtime → model:** closed default, provider allowlist, redaction, trace/egress evidence, no silent cloud fallback.
6. **Cross-system A2A:** dedicated delegated identity, bounded lifetime, isolated credentials, per-hop authorization; **not built**.
7. **Persistence:** distinguish mutable checkpoint, ledger record and durable audit; define retention, backups, restoration and erasure requirements.

## Why not add more infrastructure now?

No demonstrated need for Temporal, a dedicated operator, cross-region quorum, or a distributed registry. Phase 9 adds an optional single-node Kafka path (ADR-017): it is off by default, it is not HA, and the default ingest path is still the inline write-through. Phase 10 keeps one supplier-policy join on the Python consumer and does not add Debezium, Apicurio, or Flink (ADR-018). Phase 11 can open one MOCK read-only review from that join without changing the acknowledgement side effect (ADR-019). Phase 12 keeps the optional broker on one KRaft node and does not claim a measured backup (ADR-020). The current Postgres lease + idempotent database-side effect still meets the **single simulated acknowledgement**. External effects outside that ledger still need their own delivery contract.

## Canonical architecture references

- [Existing C4 / diagrams](../../architecture/) and [rendering instructions](../infra/diagrams/DIAGRAMS.md)
- [Phase-6 container, state, sequences, ERD and failure semantics](../agent-platform/phase-6-system-design.md)
- [Agent platform public future views](../agent-platform/public-architecture.md)
- [Multi-domain target](../agent-platform/multi-domain-architecture.md)
- [ADRs](../../architecture/adr/)
