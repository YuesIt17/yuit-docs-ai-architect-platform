# Agent Platform Capability Map

This is the **capability inventory** for Coraium Agent Platform. RetailPartnerX is the first existing retail reference implementation. Read with [roadmap](./roadmap.md), [public architecture views](./public-architecture.md), [open-source strategy](./open-source-strategy.md), [engineering standards](./engineering/README.md), and [delivery workflow](./delivery-workflow.md).

**Status vocabulary:** `implemented` = code exists; `verified` = reproducible recorded test; `planned` = not implemented; `optional` = no commitment without a use case. A mocked unit test is not live runtime verification.

Phases 17–20 are engineering enablement (skills, learning maps, checklists). They are not a capability row and not a new runtime. See the roadmap.

## Core platform

| Capability | Existing foundation | Required outcome / gap | Priority |
| --- | --- | --- | --- |
| Registry and admission | AgentManifest, in-process registry, API, role checks. GraphRAG invoke admits only `kp.agent.graph:KnowledgeAgent`. A `deterministic` runtime admits a fixed set of product entrypoints and their builtin tools | Sandbox network and process isolation remain declarative. Domain separation is not tenant isolation. Durable/replicated registry only if needed | P0 |
| Orchestrator choice | LangGraph GraphRAG plus one in-process Google ADK reviewer (`engineering-policy-reviewer`), unit-tested on MOCK. Live model tool-calling is not verified | No checkpoint portability. ADK streaming, cancel, and resume are not implemented | P1 |
| Agent tools and interoperability | Retrieval nodes, declarative tool schema, SSE. Engineering reviewer tool `lookup_engineering_policy` (optional MCP, default off). Supplier reviewer tool `delegate_supplier_evidence` (optional A2A, default off). Protocol tests on MOCK. AG-UI not added | Live model tool-calling still not verified. Helm for these processes not verified | P0/P2 |
| Model gateway | Direct client and LiteLLM profiles, aliases, attribution. Desktop proxy + mock aliases verified. Request-scoped alias and ungrounded outage/mock answers are unit-tested | Live Ollama-primary smoke, measured usage/budget, and a recorded egress check | P0 |
| Progressive rollout | Flagd/in-memory evaluator, kill-switch at admission. OFREP timeout or error fails closed for new runs (unit-tested). The client uses Flagd's bulk OFREP route | Live API admission after that client change was not re-checked in Compose. No safe mid-run cancellation | P0 |
| Durable execution | PostgreSQL ledger `agent_platform` and a lease worker for one simulated acknowledgement. Memory tests and `TEST_POSTGRES_DSN` integration passed on 2026-11-29. Default backend remains memory | Compose restart drill did not finish in that run. No Temporal. Chat audit is still in memory | P1 |
| Identity/permissions | Role ACL, Keycloak/Go BFF option | Agent identity, delegated user scopes, tool-level authorization and credential isolation | P0/P1 |
| Secrets | Vault + External Secrets Operator templates, dynamic PostgreSQL DSN design | End-to-end rotation/revocation verification, no secrets in logs or agent manifests | P1 |
| Reliability | OTel/LGTM, agent/tool/run span contract, Agent Platform Ops dashboard JSON, SLI definitions, ops runbook, MOCK gateway-retry drill | Live Grafana render of new panels; speculative SLO targets without load baseline | P1 |
| Quality feedback | Golden-set/ACL gates; `evals.feedback_cli` capture→review→promote; one Phase 7 ADK case in CI golden set | Real local judge evidence still NOT_VERIFIED | P1 |
| Knowledge and artifacts | GraphRAG, Neo4j, Qdrant, MinIO, session checkpoints. Optional Phase 9 head + outbox (`STREAMING_KNOWLEDGE` default off) with a version and ACL fence. Phase 10 adds one supplier-policy join on the Python consumer and defers Debezium, Apicurio, and Flink. Phase 11 opens one MOCK read-only review from that join on the in-memory bus. A later recheck started single-node Kafka, applied one document to live Qdrant and Neo4j, and restored an idle Postgres dump in 1648.1 ms | Provenance-aware document model, lifecycle/retention, optional scoped long-term memory. Streaming is at-least-once on one node, not exactly-once and not HA. The restore time is one idle run, not an RTO guarantee. A review was not started from Kafka | P1 |
| Regulated-data readiness | Closed default, ACL, audit and K8s hardening | Durable audit, privacy-by-design, deletion/retention, boundaries/controls evidence | P1 |

## Multi-domain expansion (proposals, not shipped)

Source of truth for the intended split and sequence: [multi-domain architecture](./multi-domain-architecture.md). Preferred default: **LangGraph / Domain Intelligence** and **Google ADK / Engineering & Governance**, with per-agent runtime choice rather than a domain-enforced framework lock. One A2A 1.0 JSON-RPC supplier-evidence task is protocol-tested between separate processes on synthetic fixtures and a MOCK model. That does not make the rest of the domain map supported. Registry manifests alone are not protocol proof. See [phase-8-evidence.md](./phase-8-evidence.md).

| Capability / domain | Existing foundation | Next evidence / safeguard | Priority |
| --- | --- | --- | --- |
| Retail GraphRAG (LangGraph) | Existing retail knowledge workflow, ACL-aware retrieval. Unchanged by Phase 8 | The supplier evidence graph is a separate fixture lookup, not this Neo4j graph | P0/P2 |
| Google ADK Policy/DevSecOps track | Engineering reviewer plus `supplier-policy-evidence-reviewer`, synthetic fixtures, server-side tool denial. Unit-tested on MOCK. An optional ADK process exists. Live model tool-calling not verified | Live LiteLLM tool-calling, and any write or approval action | P1 |
| LangGraph ↔ ADK over A2A | A2A 1.0 JSON-RPC card, task, artifact, denial, timeout, and cancel tests between two processes. Default off | Live model delegation, Helm, and full tenant isolation remain unverified | P2 |
| LangGraph Nutrition and Fitness | Deterministic nutrient table and activity steps inside a small LangGraph graph. Platform runtime name is `deterministic` so the GraphRAG cache is not reused. Synthetic adult profile only | Not a medical diet or a rehabilitation plan. Optional profile storage requires consent and was tested in memory | P2 |
| LangGraph Health Evidence | Allowlisted public URLs with fixture summaries. Red-flag text routes to emergency guidance before any summary | The public pages were not re-fetched on 2026-12-01. No diagnosis, medication, or treatment. Not a medical device | P2 |
| Healthcare regulated-data readiness | Closed default, ACL, optional Keycloak/Vault | Separate patient/tenant/purpose/consent boundaries, retention/deletion, legal/privacy/clinical risk gate; FHIR only if needed | Later |
| ADK Compliance, Approval, Policy Research | Existing general platform controls | Delegate analysis only; deterministic policy decision and trusted approval backend for sensitive actions | P2 |

**Personal Life Assistant** and **Enterprise evidence** now have synthetic in-process demos. They are not shipped offerings, not tenant isolation, and not regulatory certification. See [productization-evidence.md](./productization-evidence.md).

## Engineering Intelligence / Agentic SDLC (proposed synthetic reference)

This track is an independent **future reference application**, not a replacement for RetailPartnerX and not evidence of implementation or employment experience. See [scenario](./engineering-intelligence.md) and [evidence ledger](./engineering-intelligence-evidence.md).

| Proposed capability | Current baseline | Required next proof | Priority |
| --- | --- | --- | --- |
| Synthetic engineering context and provenance | ACL-aware retail retrieval and source citations | Original read-only issue/spec/ADR fixture; scoped access, versioned sources and prompt-injection denial | P0/P1 |
| Versioned agent skills / tool contracts | AgentManifest and declarative tool metadata | Approved read-only schemas and **enforced** tool authorization; skills are not security boundaries | P0 |
| Structured specification reviewer | Future ADK second runtime; no proven agent yet | Bounded read-only agent with schema-valid outputs, uncertainty, negative access tests and recorded runtime trace | P1 |
| AutoReview / deterministic checks | Existing CI/evaluation foundations | Synthetic rule cases, failure reports, false-positive review and trace-to-eval regression evidence | P1 |
| Human-approved patch proposal | Simulated acknowledgement ledger only (`record_demo_policy_acknowledgement`). Approval is bound to actor, digest, and version. Isolated patch generation is not implemented | Restricted fixture workspace, no automatic push/deployment | P1 / later |
| Read-only engineering adapters | MCP Streamable HTTP `lookup_knowledge` and one A2A supplier-evidence task, both default off, protocol-tested on fixtures | Live model tool selection and a Compose/Helm start of this profile are not the recorded proof | P2 |
| Engineering run evidence | OTel/LGTM and mock/deterministic evaluations | Exact commands, versioned fixtures, sanitized traces, negative cases, measured latency/tokens and explicit limitations | P1 |

**Evidence fidelity:** project-wide `planned / implemented / verified / optional` statuses remain in force. The evidence ledger adds granular stages; `MOCK_TESTED` never implies a live model/gateway test or production readiness. No employer-specific source material belongs in the public reference.

## Product and document intelligence

| Capability | Existing | Carefully scoped improvement |
| --- | --- | --- |
| Image/label OCR | RapidOCR ONNX on CPU; MOCK CI mode; PDF rasterization; ADR-007 | Benchmark on real permitted samples; image preprocessing and confidence/failure reporting |
| Structured PDF extraction | Existing PDF/image ingest | Evaluate optional **Docling** adapter for tables, reading order, page coordinates and structure; keep RapidOCR for light CPU OCR |
| Normalized documents | MinIO raw/recognized/export, GraphRAG ingestion | Canonical parsed document with text, table, page, bbox, source hash, parser version, classification and citation provenance |
| Retrieval quality | Vector/graph hybrid, semantic cache and ACL checks | Chunking by structure, no leakage on caches, offline retrieval quality dataset, measurable latency/accuracy trade-offs |
| OCR parser choice | Current RAPIDOCR/MOCK switch | Benchmark before adopting Docling; LlamaIndex is an indexing/RAG integration option, **not a required OCR engine** |

Prefer **one** additional parser when measurements justify it; no default cloud OCR, no speculative VLM stack.

## Platform foundation versus vendor adapters

| Need | Existing choice | Do not add until needed |
| --- | --- | --- |
| Runtime | LangGraph GraphRAG and one in-process Google ADK reviewer | Other agent frameworks, or a second ADK agent without a new use case |
| Serving | Ollama local; optional self-hosted vLLM + LiteLLM | Three managed clouds, KV-aware routing without GPU evidence |
| Orchestration | LangGraph checkpoints, PostgreSQL, existing Celery for ingestion | Temporal, CRD/operator unless run lifecycle needs them |
| Observability | OpenTelemetry, Prometheus, Grafana, Loki, Tempo | Datadog/Braintrust solely for brand matching |
| Evaluation | Golden sets, security tests, optional DeepEval | MLflow unless comparisons/registry justify it |
| Deployment | Compose, Docker, Helm, K8s; AWS IaC not runtime-verified | Phase 21 plans common cloud Helm values, AWS EKS and GCP GKE profiles; no runtime claim |
| Secrets | Vault + ESO templates | Another secrets manager |
| Frontend | React/TypeScript/Vite | New framework/bundler |
| Specification | Markdown roadmap/ADRs | Separate GitHub Wiki or mandatory tooling for trivial changes |

See [Roadmap](./roadmap.md) for sequence, owner-independent acceptance criteria, and explicit non-goals.

**Planned cloud gates:** [Phases 21–24](./phases-21-24-cursor.md) cover portable object storage/workload identity, Cloudflare edge and Workers AI, managed AWS data services and release verification. All remain planned; no status promotion from this brief.

## Evidence matrix for interviews

Every capability should have: linked code, test, whether test used MOCK or real runtime, negative/failure scenario, observed metric/trace where applicable, and a candid limit. Avoid claims of production healthcare compliance, large-scale operation, live cloud routing or ADK support before demonstrated.
