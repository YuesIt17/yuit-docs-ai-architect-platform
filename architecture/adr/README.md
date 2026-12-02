# Architecture Decision Records

ADR registry for the RetailPartnerX Knowledge Platform. Format: Status → Context → Criteria → Options → Decision → Consequences.

| # | Topic | Status |
| - | ----- | ------ |
| [ADR-001](ADR-001-llm-serving.md) | LLM Serving (Ollama / vLLM / MOCK) | Accepted |
| [ADR-002](ADR-002-vector-db.md) | Vector DB (Qdrant + in-memory MVP) | Accepted |
| [ADR-003](ADR-003-graph-db.md) | Graph DB (Neo4j + GraphRAG ontology) | Accepted |
| [ADR-004](ADR-004-orchestration.md) | Orchestration (LangGraph) | Accepted |
| [ADR-005](ADR-005-security.md) | Security & RBAC / Guardrails | Accepted |
| [ADR-006](ADR-006-observability.md) | Observability (LGTM: Tempo, Loki, Prom, Grafana) | Accepted |
| [ADR-007](ADR-007-multimodal-labels.md) | Multimodal labels | Accepted |
| [ADR-008](ADR-008-sync-async-cache.md) | Sync/Async + Semantic Cache | Accepted |
| [ADR-009](ADR-009-object-store.md) | Object Store (MinIO) | Accepted |
| [ADR-010](ADR-010-bff-auth.md) | Real login: Keycloak and a Go BFF | Accepted, optional |
| [ADR-011](ADR-011-agent-manifest-registry.md) | Agent manifest & registry | Accepted |
| [ADR-012](ADR-012-genai-gateway.md) | GenAI gateway (LiteLLM) | Accepted |
| [ADR-013](ADR-013-feature-flags.md) | Feature flags (Flagd / OpenFeature) | Accepted |
| [ADR-014](ADR-014-adk-runtime.md) | Second runtime (Google ADK reviewer) | Accepted |
| [ADR-015](ADR-015-durable-agent-runs-and-approval.md) | Durable agent runs and human approval | Accepted |
| [ADR-016](ADR-016-mcp-a2a-interoperability.md) | MCP Streamable HTTP and A2A 1.0 JSON-RPC slice | Accepted |
| [ADR-017](ADR-017-transactional-outbox-and-optional-kafka.md) | Transactional outbox and optional single-node Kafka | Accepted |
| [ADR-018](ADR-018-python-stream-enrichment.md) | Python supplier-policy join; defer Debezium, Apicurio, Flink | Accepted |
| [ADR-019](ADR-019-readonly-supplier-review.md) | Read-only supplier-policy review on the run ledger | Accepted |
| [ADR-020](ADR-020-single-node-kraft.md) | Single-node KRaft; defer Strimzi | Accepted |
| [ADR-021](ADR-021-deterministic-product-runtime.md) | Product agents use a deterministic runtime name | Accepted |
| [ADR-022](ADR-022-patch-text-until-isolation.md) | Engineering patches stay text until isolation is proven | Accepted |
| [ADR-023](ADR-023-license-requires-owner.md) | No license change without the repository owner | Accepted |
| [ADR-024](ADR-024-engineering-enablement-is-guidance.md) | Engineering enablement is repository guidance | Accepted |
