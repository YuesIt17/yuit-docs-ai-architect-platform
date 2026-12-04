# Coraium Agent Platform Roadmap

A pragmatic plan to evolve **Coraium Agent Platform**, whose first working reference application is **RetailPartnerX Knowledge Platform**, into a **secure, self-hosted, multi-runtime Agents Platform**. This is a reusable engineering portfolio, not a clone of a single employer's technology stack.

The existing course GraphRAG use case remains operational. New capabilities must reuse proven components, stay testable on a laptop, and demonstrate concrete platform contracts, security, recovery, and developer experience.

For the multi-domain direction and LangGraph/ADK/A2A responsibilities, see the [multi-domain architecture](./multi-domain-architecture.md), [public architecture views](./public-architecture.md), and [open-source strategy](./open-source-strategy.md). For related source-of-truth documents, see the [capability map](./capabilities.md), [Engineering Excellence standards](./engineering/README.md), and [specification/delivery workflow](./delivery-workflow.md). These capture document intelligence (RapidOCR/optional Docling), Vault/ESO verification, Python/TypeScript/Go engineering quality, algorithmic reasoning and lightweight OpenSpec-compatible requirements without adding a new mandatory toolchain.

## Principles and scope

| Principle | Decision |
| --- | --- |
| Framework-agnostic platform | One external agent API and declarative manifest; **LangGraph** is the existing runtime and **Google ADK** is an optional second runtime |
| Runtime choice | Choose a runtime per agent at registration/invocation. Do **not** promise checkpoint or workflow portability between frameworks |
| Closed LLM perimeter | Default to MOCK / Ollama (CPU) / self-hosted vLLM (GPU when available). LiteLLM Proxy is optional; external providers are explicit opt-in, never the default |
| Reuse before adding | Preserve Neo4j + vector RAG, PostgreSQL, Celery/Redis ingestion, Keycloak + Go BFF, OTel/LGTM, Helm and existing CI evaluations |
| Security boundary | Authorize at admission **and** before tool execution; distinguish a manifest declaration from enforced sandbox/network policy |
| Evidence | **Configured ≠ tested ≠ runtime-verified ≠ production-ready.** Never claim scale, safety, compliance or failover without measurements |
| Incremental delivery | One end-to-end reference-agent slice before extra protocols, control planes or cloud adapters |
| Documentation | Keep ADRs, architecture diagrams, README and presentation claims aligned with actual implementation; do not hand-edit generated diagrams |
| Deliverables | Public portfolio and reproducible local demo; a demo video and cloud infrastructure are optional |

**Explicit non-goal:** implementing every vendor tool mentioned in one job description. Prefer portable engineering capabilities and explain substitute technologies.

## Current baseline (main branch)

The entries below describe code and documentation, **not necessarily a live integration test**.

| Capability | Current evidence | Limit / next proof |
| --- | --- | --- |
| GraphRAG reference agent | Fixed LangGraph workflow, ACL-filtered Neo4j/vector retrieval, citations; existing evaluation gate | Fixed workflow is not a planning/reflection agent |
| AgentManifest and Registry | Pydantic/YAML manifests, disk and in-memory API registry; LangGraph invoke via ChatService; [ADR-011](../../architecture/adr/ADR-011-agent-manifest-registry.md) | Manifest tools, sandbox, model, memory and entrypoint are not all enforced as generic runtime bindings; registration is in-process |
| Gateway | Direct client plus LiteLLM Proxy profiles and per-agent/team attribution; [ADR-012](../../architecture/adr/ADR-012-genai-gateway.md). Desktop proxy + mock aliases verified. Chat passes the alias per request. Marked gateway mocks and provider errors clear citations (unit-tested) | Live Ollama as primary behind the proxy, usage correctness, and egress still need evidence |
| Feature flags | Flagd OFREP/in-memory, model/prompt variants, start-of-run kill-switch and audit; [ADR-013](../../architecture/adr/ADR-013-feature-flags.md). OFREP outage fails closed for new runs (unit-tested) | Live Flagd smoke; active-run cancellation is not implemented |
| State and background work | LangGraph session checkpoints (PostgreSQL in live mode); Celery for **document ingestion** | Checkpoints do not alone guarantee idempotent durable agent jobs, approval, or resume APIs |
| Identity and security | Role-based retrieval ACL; optional Keycloak + Go BFF; Kubernetes hardening, secrets options and audit | Separate agent/delegated identity, tool authorization, retention, durable audit and sandbox enforcement still need work |
| Observability and evaluation | OTel → Prometheus/Grafana/Loki/Tempo; allowlisted agent/tool/run spans (Phase 7); deterministic golden-set and ACL CI gate; optional DeepEval wiring; local trace→review→promote CLI | Real-model judge results not recorded; live Grafana rendering of Agent Platform Ops marked separately |
| Reference agents | `graphrag-chat` is invokable; `label-assistant` is registered but has a separate vision API/stub invoke | Prove a second agent using shared platform contract, not merely a second manifest |
| K8s and IaC | Docker/Compose, Helm, local K8s hardening; AWS Terraform materials | No verified CRD/operator, cloud production cluster, or multi-cloud operation |

**Baseline verification gate:** rerun tests, diagrams drift check and local integration smoke tests after each phase. Keep setup instructions and failure evidence alongside success evidence.

## Multi-domain product direction (proposed)

The platform must become **domain-agnostic** without discarding RetailPartnerX. The preferred initial specialization is **LangGraph / Domain Intelligence** (existing Retail GraphRAG; proposed Health Evidence, Nutrition and Fitness) and **Google ADK / Engineering & Governance** (proposed DevSecOps Review, Policy Research, Compliance Coordination and Approval Requests). This is an **organizational default, not a framework limitation or a claim of runtime superiority**. Every agent selects its own runtime by manifest and measured functional/operational needs.

**A2A** is for authorized **inter-service** delegation between independently deployed agents, not for ordinary local calls. The first slice is an ADK supplier-policy reviewer requesting synthetic evidence from a separate LangGraph process (protocol-tested, MOCK model). That process is not the Neo4j Retail GraphRAG graph. A later demonstration may connect Food, Nutrition and Fitness; do not transmit sensitive health data to unrelated agents. Details: [multi-domain architecture](./multi-domain-architecture.md) and [phase-8-evidence.md](./phase-8-evidence.md).

**Product scope:** a future Personal Life Assistant may cover food, fitness and health education; enterprise applications may cover retail and engineering governance. Healthcare clinical functionality, patient data integrations, medical-device claims and regulated deployment are **not** in the initial MVP; assess regulatory and safety requirements before any such expansion. Initial demos use synthetic data.

## Target architecture

```mermaid
flowchart TB
  Surf[Product UI / API] --> Admission[Agent API: admission and request identity]
  Admission --> Reg[Manifest Registry and policy resolution]
  Reg --> Dispatch[Runtime dispatcher]

  Dispatch --> LG[LangGraph adapter / existing GraphRAG]
  Dispatch --> ADK[Optional Google ADK adapter / tool agent]

  LG --> Tool[Authorized tool execution boundary]
  ADK --> Tool
  LG --> Gateway[Shared model access / LiteLLM Proxy optional]
  ADK --> Gateway
  Gateway --> Local[Local Ollama / vLLM]
  Gateway -. explicit opt-in .-> Cloud[Managed provider adapter]

  Tool --> KB[ACL-aware Neo4j / vector / artifact stores]
  Dispatch --> Runs[Run store: lifecycle, approvals, recovery]
  Dispatch --> Controls[Flagd / emergency controls]
  Dispatch --> Obs[OTel traces, audit, metrics, evaluation]
  Tool --> Obs
  Gateway --> Obs
```

The diagram is a **target**, not a deployed topology. A runtime adapter is a contract for invocation and events; LangGraph and ADK retain their own internal execution semantics. Common platform policy must not depend on framework-specific prompt instructions.

### Minimal shared contracts

- **Agent definition:** immutable `agent_id` + manifest version, runtime type, approved entrypoint, tools, model alias, data classification and permissions.
- **Invocation:** principal/delegation context, request/session/run IDs, input, deadline, idempotency key and runtime selection **from the registered manifest**.
- **Result/events:** normalized status and streaming envelope (start, progress/tool event, approval required, completed, failed); preserve native runtime metadata without pretending identical internal state.
- **Control:** authorize, cancel, stop, resume and flag-check at well-defined boundaries; fail predictably on unsupported capabilities.
- **Observability:** common trace/correlation IDs, agent and manifest versions, model route, tool outcome, latency, token usage, security decision; scrub sensitive data.
- **Persistence:** runtime-specific checkpoints behind adapters plus a platform-owned run ledger; do not deserialize ADK state as LangGraph state or vice versa.

**Important:** switching `runtime: langgraph` to `runtime: adk` is not a conversion tool. Implement a different compatible agent behind the same platform API and compare outcomes on shared evaluation cases. Existing sessions stay bound to their original runtime/version.

## Delivery plan (capabilities before technologies)

Each phase needs an ADR when a real trade-off warrants one, executable tests, documented limitations and a reproducible demonstration. Phases **1–4** exist in code. Phase 4's live LiteLLM + Ollama + Flagd smoke is **BLOCKED** (Docker engine unavailable on 2026-11-29); see [phase-4-evidence.md](./phase-4-evidence.md). Phase 5 has one in-process ADK reviewer, unit-tested on MOCK. Live model tool-calling is **not verified**. The subsequent phase sections and their linked evidence record implementation and verification independently; Phases 21–24 are planned.

### Foundation already implemented — Phases 1–3

- **Phase 1 / [ADR-011](../../architecture/adr/ADR-011-agent-manifest-registry.md):** manifest schema, Registry, discovery, basic authorization and current LangGraph invoke.
- **Phase 2 / [ADR-012](../../architecture/adr/ADR-012-genai-gateway.md):** direct/LiteLLM configuration, local aliases, route/usage attribution. Desktop LiteLLM Compose (`gateway` profile) + `LLMClient` is **verified** (`/v1/models`, `chat-mock`, `chat-default` mock failover). Live Ollama as primary behind the proxy remains **not verified** until `--profile llm` is exercised.
- **Phase 3 / [ADR-013](../../architecture/adr/ADR-013-feature-flags.md):** in-memory/Flagd evaluation, start-of-run kill-switch, flags and audit fields. OFREP outage fails closed in unit tests. **Live Flagd and mid-run cancellation are not verified**.

### Phase 4 — Harden the first end-to-end platform slice (P0)

**Goal:** manifest registration causes real, policy-enforced execution of the existing GraphRAG agent; the local infrastructure can be reproduced.

- Run and record the actual LiteLLM + Ollama + Flagd Compose path, including an unavailable dependency. **Not verified** in CI. Commands are in [genai-gateway.md](./genai-gateway.md) and [feature-flags.md](./feature-flags.md). Mark a run **BLOCKED** when Docker is down.
- Shared mutable per-request model routing is removed. Concurrent alias isolation is unit-tested. `team_id` remains the process setting.
- GraphRAG admission checks manifest version (audit), the approved LangGraph entrypoint, builtin tool ids, and the LiteLLM alias allowlist. Sandbox network and process isolation stay declarative.
- Unauthorized tool, model, runtime, and role paths return an explicit error. There is no tenant id; role clearance is unchanged.
- Flagd timeout/outage fails closed for new runs. In-flight tool cancellation is not implemented.
- Marked gateway mocks and provider exceptions are not returned as cited KB answers. The direct MOCK success path is unchanged.
- Closed-provider allowlist for admin `base_url` is unchanged. Observable egress of the gateway profile is **not verified**.

**Exit evidence:** unit and eval tests for the items above. The 2026-11-29 local run is in [phase-4-evidence.md](./phase-4-evidence.md): unit and deterministic eval **PASS** on MOCK; Compose smoke **BLOCKED** because Docker was not running. No production-readiness claim. Google ADK and A2A are not part of this slice.

### Phase 5 — Optional second orchestrator: Google ADK (P1)

**Goal:** prove **two independently implemented reference agents** share one platform API and controls, while preserving the fixed LangGraph GraphRAG workflow.

- Add a narrow `AgentRuntimeAdapter` interface: validate capabilities, invoke/stream events, return run status, cancel if supported, and expose resume semantics only where implemented.
- First adapter wraps the existing LangGraph execution; second adapter runs a small **self-hosted Google ADK Policy/DevSecOps read-only tool-using agent** via the same registered manifest/dispatcher.
- ADK runs locally in a Python process/container, using a tool-calling-capable local model through the **existing LiteLLM Proxy** when the gateway profile is active; avoid implicit calls to Vertex/Gemini or other external APIs.
- Integrate one **real** allowlisted knowledge tool (read-only policy lookup), sharing principal permissions and audit. Do not map arbitrary manifest entrypoints to unrestricted Python imports or arbitrary executable tools.
- Provide agent-specific runtime selection (e.g. `runtime: langgraph` / `runtime: adk`). If a user-facing runtime switch is added, route to the separately defined agent and clearly state that existing session checkpoints cannot migrate.
- Test both runtimes for permission boundaries, gateway use, correct trace labels, failure propagation and equivalent **platform** API results. Compare output quality on a small common dataset; do not promise identical outputs.
- Optional: ADK sub-agents or a bounded planner/reflection loop only if needed to prove a non-fixed agent pattern.

**Exit evidence:** `engineering-policy-reviewer` is registered and invoked through the same API as `graphrag-chat` ([adk-runtime.md](./adk-runtime.md), [ADR-014](../../architecture/adr/ADR-014-adk-runtime.md)). Unit tests cover the shared response contract, the read-only lookup, denied tools/roles/models, a prompt injection inside a fixture, gateway failure, timeout, and concurrent alias arguments. Direct MOCK chooses the lookup deterministically; that is not live model tool-calling. Live LiteLLM and Ollama were **not verified**. ADK streaming, cancel, and resume are not implemented. Checkpoints are not portable. A2A is not part of this slice.

### Phase 6 — Durable execution and human approval (P1)

**Goal:** demonstrate reliable execution of at least one meaningful long-running action independently of the specific agent framework.

- Write [ADR-015](../../architecture/adr/README.md) for the smallest run ledger + worker/queue approach; prefer existing PostgreSQL and Redis/Celery where suitable. **Do not introduce Temporal** without a demonstrated orchestration gap.
- Define state transitions: `queued → running → waiting_approval → resuming → succeeded/failed/cancelled`, including timeouts, retries and terminal states.
- Add human approval/rejection before a **simulated sensitive write**; bind approval to identity, action, version and expiry.
- Add idempotency keys and a side-effect ledger; recover a crashed worker without executing a previously committed action twice.
- Add SSE heartbeat/reconnect and replay of run status/events; retain the existing UI path. WebSockets only if bidirectional interaction actually requires them.
- Recheck authorization, kill-switch and tool policy **before each sensitive action and on resume**. Enforce tool execution deadlines and explicit network permissions; manifests alone are not sandboxes.
- Add an SLO draft and a small failure drill (stuck run, gateway outage or denied approval).

**Exit evidence:** one simulated acknowledgement can be queued, paused for a different compliance officer, and committed once. Memory tests and PostgreSQL integration on 2026-11-29 cover crash redelivery, lease fencing, and a unique side-effect row. See [agent-runs.md](./agent-runs.md), [phase-6-system-design.md](./phase-6-system-design.md), and [phase-6-evidence.md](./phase-6-evidence.md). The Compose restart drill in that run did not finish. This is not a general human-in-the-loop product, and it is not exactly-once for effects outside the ledger. Live model tool-calling was not run.

### Phase 7 — Evaluation feedback loop and operational visibility (P1)

**Goal:** turn existing observability and CI evaluations into an actionable, privacy-aware quality and reliability process.

- Keep **OTel + LGTM** as the primary observability stack; enrich agent/tool spans with correlation, runtime, manifest version, gateway alias, outcome, retry and approval status.
- Define a few meaningful **agent-specific SLIs/SLOs**: accepted run completion rate, time-to-result, tool error rate, gateway availability, unauthorized-action blocks and recovery latency. Avoid speculative targets without a load baseline.
- Build **trace → redaction → human review → labeled eval case → CI regression gate** on a tiny local sample. Sensitive raw traces must not be copied into public datasets.
- Preserve deterministic ACL/no-leak tests. Run an optional local LLM-as-judge with recorded measured results; never substitute a judge score for authorization guarantees.
- Retain ACL-aware GraphRAG and artifact storage; add long-term memory only for a justified use case with isolation, TTL, delete/export and retention rules.
- Make audit durable/tamper-evident as a design step beyond current in-memory rows. Clearly differentiate technical control demonstrations from GDPR/HDS/ISO 27001/SOC 2 certification.
- Compare model cost/latency and capacity using **real local usage measurements**; document route/failover, cache correctness, token budget and provider-quota simulations. No made-up PTU/GSU reservations.

**Exit evidence (MOCK, 2026-11-30):** allowlisted telemetry tests; one ADK secret-withhold capture promoted into `golden.jsonl`; deliberate eval regression exit 1 then restore exit 0; Agent Platform Ops dashboard JSON + SLI/runbook/audit design docs. See [phase-7-evidence.md](./phase-7-evidence.md), [operational-visibility.md](./operational-visibility.md), [ops-runbook.md](./ops-runbook.md). Live Compose obs rendering and real-model judge scores remain separately marked. Long-term memory was not added.

### Phase 8 — Interoperability and platform adoption (P2)

**Goal:** prove that another product team could add a bounded agent without custom platform modifications.

- **MCP first:** expose a least-privilege read-only knowledge tool over MCP and call it from one reference agent. Measure permissions, input validation and failure behavior; share the same authorization/audit boundary.
- **A2A for the proposed cross-runtime delegation:** first prove an ADK DevSecOps reviewer requesting ACL-scoped supplier policy evidence from the independent LangGraph Retail GraphRAG system through Agent Cards, A2A task status/artifacts and identity-aware policy checks. Measure trace propagation, latency, denial, timeouts and failure behavior. Keep it optional, never mandatory for local calls; see [multi-domain architecture](./multi-domain-architecture.md).
- **AG-UI only if UI interoperability needs it:** add an adapter over existing SSE events instead of rebuilding the frontend. Keep one canonical event contract.
- Provide an agent onboarding example: manifest, approved tool, runtime choice, local gateway route, tests, logs, rollback and runbook.
- Write a concise build-vs-buy / when-not-to-use-multi-agent note. Prove the platform is useful even when a single deterministic LangGraph workflow is the best choice.

**Exit evidence (protocol integration, MOCK model, 2026-11-30):** `supplier-policy-evidence-reviewer` is invoked through the existing agent API. MCP Streamable HTTP and A2A 1.0 JSON-RPC run between local processes with denial, timeout, cancel, and replay tests. Remote flags default off. The supplier graph is not Neo4j GraphRAG. Live model tool-calling, Helm, and the Compose profile start are not part of that proof. See [phase-8-evidence.md](./phase-8-evidence.md), [interop-runbook.md](./interop-runbook.md), and [ADR-016](../../architecture/adr/ADR-016-mcp-a2a-interoperability.md). AG-UI was not added.

### Phase 9 — Optional streaming knowledge (P2)

**Goal:** give a knowledge update an authoritative version and an incremental projection, without changing ingestion when the flag is off.

- One Postgres transaction writes `document_heads` and the outbox row in schema `streaming_knowledge`. The unused `init.sql` outbox is not that table.
- `STREAMING_KNOWLEDGE` defaults off. On, Neo4j and Qdrant updates for that document run in the consumer, one `doc_id` at a time.
- A streaming read is returned only when the projection version matches a published head and `can_access` passes. `revoke_document` requires `compliance_officer`.
- Kafka is an optional single-node KRaft Compose profile (`apache/kafka:3.9.1`). No Strimzi, no Helm Kafka, no second broker.
- Delivery wording is at-least-once on one node. Not exactly-once. Not HA. Not production-ready.

**Exit evidence (2026-12-01):** the 13 acceptance rows in [phase-9-evidence.md](./phase-9-evidence.md) and [ADR-017](../../architecture/adr/ADR-017-transactional-outbox-and-optional-kafka.md). A later recheck started the Compose broker, Postgres, Qdrant, and Neo4j. Those rows follow [phase-9-derived-acceptance.md](./phase-9-derived-acceptance.md). The reviewed brief in [phase-9-cursor.md](./phase-9-cursor.md) is stricter and was not the list this code was written against.

### Phase 10 — One stream enrichment, defer the rest (P2)

**Goal:** keep one supplier-to-policy version row on the Python consumer, and record why Debezium, Apicurio, and Flink are not added for that row.

- The same outbox publishes `supplier_policy.changed`. There is no second publisher.
- The consumer writes supplier id, policy `doc_id`, and policy version. A stale version, a duplicate event, and a revoke are negative tests.
- The Phase 9 fence is unchanged. No new cache tier.
- Debezium, Apicurio, and Flink are not installed. See [ADR-018](../../architecture/adr/ADR-018-python-stream-enrichment.md).

**Exit evidence (in-process, 2026-12-01):** [phase-10-evidence.md](./phase-10-evidence.md). The join used the existing `sup-pol-002` fixture text. That join was not replayed through Kafka.

### Phase 11 — Read-only review after a supplier-policy change (P2)

**Goal:** open one MOCK review run when the watermark shows the published version, without acknowledging the policy.

- The caller is `svc-adk-reviewer` with role `category_manager`. Event roles are ignored.
- Action `supplier_policy_change_review` does not insert `agent_run_side_effects`.
- `record_demo_policy_acknowledgement` is unchanged.
- Duplicate identity, stale and revoked versions, kill switch, and caps are tested in process.
- A live Kafka trigger was not built.

**Exit evidence (in-process, 2026-12-01):** [phase-11-evidence.md](./phase-11-evidence.md) and [ADR-019](../../architecture/adr/ADR-019-readonly-supplier-review.md).

### Phase 12 — Deployment evidence for the optional path (P2)

**Goal:** record the single-node broker decision, the checks that were actually started, and one bounded in-process smoke.

- The `streaming` profile was started on a later recheck. `obs`, `gateway`, `flags`, `llm`, and `interop` were not started.
- Helm template rendered. The chart was not installed. NetworkPolicy enforcement was not tested.
- Strimzi stays deferred. See [ADR-020](../../architecture/adr/ADR-020-single-node-kraft.md). The laptop broker runs as root so it can format its volume.
- One idle dump and restore of `streaming_knowledge` and `agent_platform` matched row counts. Restore took 1648.1 ms on this machine. That is not an RTO guarantee. See [streaming-runbook.md](./streaming-runbook.md).
- A 50-sample in-process smoke is in [load-report.md](../quality/load-report.md). It is not the chat baseline.

**Exit evidence (2026-12-01):** [phase-12-evidence.md](./phase-12-evidence.md). The reviewed brief asked not to implement Phases 10–12 in the Phase 9 change. They are recorded here because that code is already on this branch. Gaps against the reviewed brief are not marked passed.

### Phase 13 — Enterprise intelligence (synthetic)

One Northwind Pantry supplier and one product. The report cites the current policy, separates violations, missing evidence, and inconclusive rules, and does not certify compliance. Guest and associate calls are denied. A requested older version does not open a new run.

### Phase 14 — Engineering intelligence (synthetic)

ISSUE-14 in a fixture repository. AutoReview is deterministic. Human approval uses the existing run ledger. The candidate is patch text. Process execution is `NOT_IMPLEMENTED`.

### Phase 15 — Personal intelligence (synthetic)

Nutrition totals, a general activity plan, and allowlisted public-guidance citations. The Food → Fitness journey transfers only an allowlist. Health evidence is a separate call. This is not a medical device.

### Phase 16 — Adoption candidate

An unpublished Python client, an in-process quickstart, contribution and security docs, and a release checklist. No license was chosen. Nothing was tagged or published.

**Exit evidence (2026-12-01, Windows, Python 3.14.6):** [productization-baseline.md](./productization-baseline.md) and [productization-evidence.md](./productization-evidence.md). Python 3.12 was not installed on this machine. Live model and broker gates from earlier phases were not re-run.

## Engineering enablement (not a product runtime)

Phases 17–20 add repository guidance for the human founder and for coding agents. They do not add a platform service, and they do not move any earlier BLOCKED or NOT_VERIFIED gate to passed. Decision: [ADR-024](../../architecture/adr/ADR-024-engineering-enablement-is-guidance.md). Evidence: [phases-17-20-evidence.md](./phases-17-20-evidence.md).

### Phase 17 — Agentic engineering harness

Roles, a single skill catalog under `.agents/skills/`, a permission matrix, and workflow templates. The human founder keeps architecture, platform, security-exception, and release authority. Markdown does not enforce permissions. See [engineering/harness/README.md](./engineering/harness/README.md).

### Phase 18 — Engineering knowledge system

A learning map under [docs/learning](../learning/README.md): system and code maps, six journeys (including ACL revoke), and a concept index. `tools/learning/check_refs.py` checks local links and source-commit ancestry. It does not prove the sentences still match the code. Diagrams stay in `architecture/`.

### Phase 19 — Personal engineering academy

An opt-in tutor. The first three sessions use `client.ts`, `ChatService`, and the Go BFF. A six-week plan is adjustable and is not a mastery promise. Private notes are gitignored. See [docs/learning/academy](../learning/academy/README.md).

### Phase 20 — Continuous engineering operations

On-demand checklists for maintenance, dependencies, release, and incidents. They reuse the existing runbooks. A 2026-12-02 scenario is a simulation, not an outage that was handled. No scheduler was added. See [engineering/operations/README.md](./engineering/operations/README.md).

## Final infrastructure delivery — Phases 21–24 (planned)

The goal is a finite **Coraium v1.0 reference platform**, not an expanding list of frameworks. The [Cloudflare + AWS target](./target-cloud-architecture.md) remains the primary reference; GCP is a second portable deployment profile. Local/closed stays supported and remains the default. One Helm chart, immutable application images, provider-specific Terraform roots, shared platform contracts and explicit cloud/model configuration. No simultaneous multi-cloud HA, no mandatory managed inference, and no deployment claim from infrastructure code.

| Phase | Goal | Exit evidence |
| --- | --- | --- |
| **21 / P0 — Portable infrastructure** | AWS EKS baseline and GCP GKE profile, workload identity, native object storage, common Helm configuration | Contract tests, static validation and same-image smoke per approved cloud; no silent FS downgrade |
| **22 / P0 — Cloudflare edge and AI** | Private Tunnel ingress, thin Worker, approved Workers AI alias behind internal LiteLLM | Edge auth/SSE/no-cache/origin-denial smoke and bounded synthetic managed inference; zero forbidden egress or unsafe fallback |
| **23 / P1 — Managed data plane** | Optional private RDS/MSK, TLS/auth, restore/replay/fencing, telemetry | Observed data correctness, recovery, cost and security tests; portable local stores remain |
| **24 / P0 — Release verification** | CI, end-to-end synthetic journey, runbooks, evidence and owner-approved release candidate | Reproducible profile-specific results, explicit blockers and cleanup; live deployment only after approval |

**One coordinated execution assignment:** [Phases 21–24 Cursor brief](./phases-21-24-cursor.md). The [AWS and Cloudflare owner setup guide](./cloud-lab-owner-setup.md) separates account preparation and paid lab operations from implementation. These are new planned phases, not accomplished work. Record separate states for code/config, offline tests, AWS, GCP, Cloudflare edge, Workers AI, managed data and optional models. The AWS reference is only complete after observed target gates. GKE can remain validated/configured until a separate lab is approved. A release candidate may be locally verified without claiming cloud readiness.

## Product and engineering quality tracks (cross-cutting)

These are **not competing phases**: apply them as relevant to each P0/P1 capability. Refer to the [capability map](./capabilities.md) for current evidence and gaps.

- **Document intelligence:** keep RapidOCR for local CPU label OCR; benchmark optional Docling on tables, page structure and citations before adopting it. Use versioned normalized document/provenance contracts and evaluate OCR accuracy on permissible real-world samples. LlamaIndex is optional ingestion/indexing integration, not an OCR requirement.
- **Secrets and identity:** keep the existing Vault + External Secrets Operator design; validate live dynamic-credential rotation and deny overbroad agent tool credentials. Do not introduce another secret store.
- **Backend and BFF quality:** apply responsibility-based architecture, useful Python docstrings, idiomatic Go documentation, typed public contracts, testing, concurrency and explicit timeouts; avoid giant handlers and cosmetic rewrites.
- **Frontend quality:** retain React/TypeScript/Vite; adopt pragmatic Feature-Sliced Design boundaries, type-safe API/events, accessibility and focused tests without adding an unnecessary UI/state framework.
- **Algorithms in production:** apply hashing, graph traversal, caching, queues, rate limits, state machines and retry algorithms where appropriate. Document invariants, complexity and trade-offs; avoid bespoke implementations of solved infrastructure problems.
- **Specification-driven delivery:** use the [delivery workflow](./delivery-workflow.md). Capture behavior and acceptance tests in lightweight specs, decisions in ADRs, and proofs in tests/evidence. OpenSpec-compatible structure is optional until a real feature justifies it.
- **Additional quality gates:** contract testing across Python/Go/TypeScript and runtimes; basic supply-chain hygiene, performance baselines, retention/deletion and resilience tests.

## Optional follow-ups — only when justified (P3)

| Candidate technology | Current equivalent / trigger to add | Decision |
| --- | --- | --- |
| Google ADK | LangGraph exists; add **one** optional ADK runtime for genuine multi-runtime coverage | Included in Phase 5 |
| Temporal | LangGraph checkpoints + PostgreSQL/Redis/Celery available; add only if durable cross-service coordination cannot be met cleanly | Deferred |
| Kubernetes Agent CRD/operator | Helm and manifest registry already work; only add if reconciliation/multi-tenant lifecycle becomes a concrete requirement | Deferred, not a sketch for résumé keywords |
| Kustomize | Helm already provides deployment variants; add if cluster overlays solve actual configuration complexity | Deferred |
| MLflow | Existing eval reports, prompt version fields, local files; add for reproducible experiment tracking if multiple versions need comparison | Optional after Phase 7 |
| Braintrust / Datadog | OTel + Tempo/Loki/Grafana + DeepEval cover local fundamentals; optional export/integration if an employer or deployment requires it | Not a core dependency |
| GCP/Azure/Bedrock | AWS IaC is not runtime-verified; Phase 21 adds a GKE portability profile and Phase 22 gates managed inference independently | AWS is the reference; GCP portability is planned; Azure and additional provider routes remain optional |
| vLLM GPU and KV-cache-aware routing | vLLM profile exists but GPU runtime not verified; evaluate only with suitable hardware and measured cache-aware serving | Deferred |
| PTU / GSU / provisioned throughput | Can model quotas, utilization, overflow and cost using local simulations | No claim of real reserved capacity |
| SOC 2 / ISO 27001 / HDS | Security practices and data handling controls exist as demos | Learn requirements and evidence mapping; **no certification claim** |

## Portable skill mapping (not a single-employer checklist)

| Engineering capability | Concrete portfolio proof |
| --- | --- |
| Platform API and control plane | Versioned agent manifest, registry, runtime dispatch and admission policy |
| Distributed systems and operational correctness | Run ledger, idempotency, restart/resume, bounded retries and failure injection |
| Agent frameworks and tool use | LangGraph GraphRAG + optional local ADK agent, both behind platform contracts |
| AI model infrastructure | Local LiteLLM/Ollama path, per-request routing, usage/cost attribution, explicit failover |
| Security and regulated-data readiness | Scoped agent/user identity, tool authorization, no-egress default, sensitive-data redaction and audit |
| AI reliability and evaluation | Trace/span correlation, actual SLI baselines, eval gating and trace-to-eval feedback |
| Developer experience and architecture | Second-agent onboarding without core API rewrite, ADR trade-offs, minimal runbooks |

## Evidence and acceptance checklist

Before marking any work *verified*, record:

1. **Code:** implemented module and manifest changes.
2. **Tests:** exact command, environment and successful/failed result.
3. **Integration:** mock versus real local Ollama/LiteLLM/Flagd; network/perimeter assumptions.
4. **Failure modes:** one negative test, recovery behavior and security boundary.
5. **Artifacts:** a trace, audit sample, small eval report and linkable documentation.
6. **Honest limits:** local/single-node versus replicas; simulated versus real provider; no unearned production or compliance claims.

**Implementation order:** verify/harden existing Phases 1–3 → multi-runtime reference agent → durable run lifecycle → trace-to-eval reliability loop → interoperability only where useful → optional streaming knowledge data plane → conditional enrichment, proactive triggers and deployment verification. Avoid packaging work with no demonstrated runtime benefit.

## Domain expansion track (P2 / later)

- Preserve current Retail GraphRAG as the first working domain product. Extract reusable platform contracts only when justified by a second consumer.
- Add synthetic-data LangGraph **Nutrition Assistant** and **Fitness Planner** after the multi-runtime platform slice; add **Health Evidence** as a source-grounded educational workflow, not a medical diagnosis service.
- Use ADK for **DevSecOps Reviewer, Compliance Coordination, Approval Requests and Policy Research** as the initial technical-governance track; policy decisions and approvals require deterministic trusted backends.
- Demonstrate at least one Food → Nutrition → Fitness user journey, and one real cross-runtime A2A delegation, with tests and provenance. Do not route every action through A2A.
- Consider FHIR, regulated healthcare data/hosting or patient workflows only after an explicit use-case and privacy/legal/clinical-safety gate.

## Engineering Intelligence / Agentic SDLC reference track (proposed)

This is a **separate synthetic application scenario** on Coraium Agent Platform, not an alternative architecture or a claim about work performed at any employer. It demonstrates transferability beyond RetailPartnerX without changing the existing GraphRAG implementation. Read [scenario and boundaries](./engineering-intelligence.md) and [acceptance/evidence ledger](./engineering-intelligence-evidence.md).

**Candidate vertical journey:** fictional engineering requirement → authorized retrieval with provenance → structured, testable specification → deterministic architecture/security checks → human-bound approval → proposed patch in a restricted synthetic workspace → allowlisted tests/review → sanitized trace and evaluation report. **No autonomous production deployment.** This journey is a *long-term target*, not a Phase 4 deliverable; approval, isolation and resumability must be verified before any patch-writing or execution.

| Existing phase | Scope extension | Exit evidence |
| --- | --- | --- |
| **4 / P0** | Versioned read-only skill/tool contracts and synthetic context fixture, alongside the existing LiteLLM/Flagd/admission hardening | Unauthorized tool, route, and injection-like document content cannot escalate privileges; do not call declarative skill rules a sandbox |
| **5 / P1** | Independent read-only engineering specification or policy review agent as an optional ADK reference | Schema-validated spec, two real runtime agents with a shared external API, bounded tools and explicit failures |
| **6 / P1** | Identity/action/version/digest-bound approval, isolated proposed-patch artifact and durable recovery | Rejected/expired/replayed approvals deny mutation; isolated fixture only; no actual code execution before separately verified containment |
| **7 / P1** | Deterministic AutoReview rules, synthetic golden cases, privacy-safe traces and evaluation feedback | False-positive/negative review, provenance and measured tool/model cost; a redacted trace is reproducible as a regression |
| **8 / P2** | One scoped synthetic issue/wiki/repository MCP read-only adapter; optional A2A evidence delegation | Real protocol and ACL checks with denial, timeout, agent identity and trace evidence, if used |
| **Later** | Verified process/network isolation, resource quotas, load/capacity tests and cross-run memory only when justified | Negative isolation and saturation results documented; no production-grade claims from an untested container |

**Execution rule:** complete the narrow read-only specification-review slice before adding patch generation. No new queue, framework, tool fleet, sandbox or integration solely for a diagram. Synthetic repositories and docs must be original; do not import proprietary X5 content, credentials, architecture or code.

**Detailed evidence taxonomy:** keep the capability map's current statuses; the [Engineering Intelligence evidence ledger](./engineering-intelligence-evidence.md) may distinguish `DESIGN_ONLY`, `CONFIGURED`, `MOCK_TESTED`, `RUNTIME_VERIFIED` and `LOAD_TESTED` without claiming production readiness.

## Learning alongside implementation

Study only when needed to explain or implement an upcoming milestone: ADK Runner/Session/Tool APIs while building the second adapter; execution/idempotency when adding HITL; model quota economics during gateway testing; healthcare privacy principles when designing retention and audit. Prefer small evidence-backed experiments over broad tutorial collections.

---

## Portfolio positioning

> A secure, self-hosted, framework-agnostic Agents Platform using an existing LangGraph GraphRAG agent and an optional Google ADK runtime. Both use common declarative registration, policy enforcement, model access, observability and evaluation contracts. Capabilities are marked as implemented, verified or planned according to actual evidence.

This is the **target portfolio description**; do not present planned ADK, durable agent execution or multi-runtime portability as shipped until the acceptance evidence exists.
