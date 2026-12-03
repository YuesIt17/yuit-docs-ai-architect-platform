<p align="center"><img src="docs/agent-platform/brand-assets/coraium-agent-platform.svg" alt="Coraium Agent Platform logo" width="280"></p>

# Coraium Agent Platform

**Secure, self-hosted infrastructure for domain-aware AI agents.**

Coraium Agent Platform is an evolving open-source-oriented engineering project that explores how to make AI agents secure, observable, testable and reusable across application domains. It originated as the **RetailPartnerX Knowledge Platform** AI Architect course project; **RetailPartnerX remains the first working LangGraph/GraphRAG retail reference application**, not the name of the shared platform.

## Current architecture — logical view

<p align="center">
  <img src="docs/agent-platform/brand-assets/coraium-current-architecture-a2a.gif" alt="Coraium architecture: agent admission, LangGraph GraphRAG, ADK reviewers, separate A2A supplier evidence task and result, ACL retrieval, LLMClient, optional LiteLLM proxy and direct model access, durable runs with human approval, and optional version-fenced Kafka knowledge updates." width="1080">
</p>

The animation illustrates **current logical data flows**, not a physical deployment inventory or live telemetry. MinIO is S3-compatible object storage in the local reference, not evidence of an AWS deployment. It shows: a request, ACL-aware retrieval, both the default direct LLMClient route and the existing optional LiteLLM proxy route (desktop proxy + mock aliases verified), a cited response, optional MCP tool lookup and the A2A supplier task from Google ADK to a separate LangGraph fixture evidence service, a durable run with an approval boundary, and optional streaming versus default write-through ingestion.

[Static architecture (PNG)](docs/agent-platform/brand-assets/coraium-current-architecture-a2a.png) · [Diagram source and evidence notes](docs/agent-platform/brand-assets/architecture-animation.md) · [Implementation system map](docs/learning/system-map.md)

## Target architecture — Cloudflare + AWS

> **Proposed design; not deployed.** The current local/self-hosted profile is preserved. AWS Terraform foundations exist but have not been applied; the Cloudflare edge and Workers AI integration, production managed data services and high-availability topology are future work.

<p align="center">
  <img src="docs/agent-platform/brand-assets/coraium-target-architecture.gif" alt="Proposed Coraium target architecture: Cloudflare edge Worker and Tunnel, AWS EKS private platform, LangGraph and ADK, LiteLLM routing to private inference or opt-in Cloudflare Workers AI and Amazon Bedrock, durable approvals and event-driven knowledge updates." width="1080">
</p>

The target keeps **one model gateway**: LiteLLM routes approved aliases to self-hosted Ollama/vLLM or explicitly authorized managed model providers such as Cloudflare Workers AI and Amazon Bedrock. Cloudflare's edge Worker is distinct from its Workers AI inference service. Closed mode never silently falls back to a cloud provider. Independently deployed LangGraph and Google ADK agents communicate peer-to-peer through **A2A** for authorized cross-runtime tasks and evidence/artifacts; MCP remains a separate scoped tool/resource protocol. The existing Phase 8 proof is a single ADK-to-LangGraph fixture task with a returned result, not general bidirectional delegation across all agents.

[Static target diagram (PNG)](docs/agent-platform/brand-assets/coraium-target-architecture.png) · [Target design, trust boundaries and validation milestones](docs/agent-platform/target-cloud-architecture.md) · [Existing AWS Terraform profile](app/infra/aws/README.md) · [Cloud delivery plan (Phases 21–24)](docs/agent-platform/phases-21-24-cursor.md) · [AWS + Cloudflare owner setup](docs/agent-platform/cloud-lab-owner-setup.md)

**What exists today:** LangGraph Retail GraphRAG, role-scoped retrieval, agent manifest/registry, one in-process Google ADK read-only engineering-policy reviewer (unit-tested on MOCK; live model tool-calling not verified), a synthetic supplier-policy reviewer with optional MCP and A2A routes that default off (protocol-tested on fixtures; see [phase-8 evidence](docs/agent-platform/phase-8-evidence.md)), an optional streaming knowledge path that defaults off (in-process head, outbox, version fence, one supplier-policy join, and one MOCK read-only review; Debezium, Apicurio, Flink, and Strimzi are not installed; a later local recheck started single-node Kafka, Postgres, Qdrant, and Neo4j and restored one idle dump in 1.6s, which is not an RTO guarantee and not HA; see [phase-12 evidence](docs/agent-platform/phase-12-evidence.md) and the [phase 9–12 matrix](docs/agent-platform/phases-9-12-evidence.md)), a PostgreSQL ledger for one simulated policy acknowledgement (memory and Postgres tests; not a general approval product), local models and optional LiteLLM gateway configuration, feature-flag controls, observability and CI evaluations. Synthetic enterprise evidence, engineering review, and personal wellness agents are registered on the same API. Patch execution, a chosen open-source license, and package publication are not done. **Not yet shipped:** AG-UI, production multi-tenancy, regulated healthcare, and live verification of LiteLLM, Ollama, Flagd, Grafana, Helm NetworkPolicy, and a Kafka-started review. Configuration is not the same as live integration verification. This is not production-ready.

**Architecture direction:** [Domain Intelligence (LangGraph) + Engineering & Governance (ADK reviewers; further agents planned) + one A2A supplier-evidence slice](docs/agent-platform/multi-domain-architecture.md). Both frameworks remain choices *per agent* rather than hard domain locks. The A2A slice does not replace local GraphRAG calls.

[Platform roadmap](docs/agent-platform/roadmap.md) · [Capability evidence map](docs/agent-platform/capabilities.md) · [Proposed diagrams](docs/agent-platform/public-architecture.md) · [Open-source strategy](docs/agent-platform/open-source-strategy.md)

---

## RetailPartnerX reference implementation

**A secure platform for multimodal analysis of corporate knowledge (GraphRAG)**, originally built for the AI Architect course. The sections below document the existing retail reference and its course-specific requirements.

> **Docs index:** [docs/README.md](docs/README.md) · **Glossary:** [docs/getting-started/Glossary.md](docs/getting-started/Glossary.md) · **ADD:** [architecture/](architecture/) · **Setup:** [docs/getting-started/SETUP.md](docs/getting-started/SETUP.md) · **Load testing:** [docs/load-testing/](docs/load-testing/)

RetailPartnerX store associates, category managers and compliance officers get grounded answers from the Product/Policy KB and demo labels **inside a closed perimeter** (no SaaS OpenAI/Anthropic), with role-based ACL and a verifiable GraphRAG path (product → allergen → policy).

---

## Course submission: minimum requirements

These criteria come from the course submission form. Everything else in the repository is **additional functionality** (see below).

### 1. Git monorepo

| Requirement | Where | Status |
| ----------- | ----- | ------ |
| `/infra`: docker-compose or Helm | [`app/infra/`](app/infra/) (`docker-compose.yml`, Helm chart) | done |
| `/backend`: agents and API | [`app/backend/`](app/backend/) (`kp/agent`, `kp/api`) | done |
| `/docs`: ADD (Markdown / PDF) | [`docs/`](docs/) · ADD [`architecture/`](architecture/) | done |

> The paths are nested under `app/` (a convenient monorepo with backend, frontend and infra side by side). The criterion's content is covered; there are no literal `/infra` and `/backend` folders at the root.

### 2. Architecture Design Document (ADD)

| Requirement | Where | Status |
| ----------- | ----- | ------ |
| Full set of diagrams (UML / C4) | [`architecture/diagrams/`](architecture/diagrams/) · [`docs/infra/diagrams/DIAGRAMS.md`](docs/infra/diagrams/DIAGRAMS.md) · C4 L1–L4 [`architecture/docs/`](architecture/docs/) | done |
| Capacity Planning section | [`docs/quality/capacity-planning.md`](docs/quality/capacity-planning.md) | done |
| Hardware sizing: VRAM, CPU, RAM | [`docs/quality/capacity-planning.md`](docs/quality/capacity-planning.md) (desktop Ollama + submission vLLM AWQ) | done |

### 3. Deep-dive demo and load report

| Requirement | Where | Status |
| ----------- | ----- | ------ |
| 5–7 min video | Removed from the repository; `video_url` cleared in [`docs/load-testing/manifest.json`](docs/load-testing/manifest.json) | not provided |
| Jaeger traces / vLLM logs | [`docs/load-testing/trace.md`](docs/load-testing/trace.md) (Tempo ≈ Jaeger) · [`docs/load-testing/loki.md`](docs/load-testing/loki.md) (Ollama) · [`ADR-006`](architecture/adr/ADR-006-observability.md) · [`vllm-profile`](docs/infra/serving/vllm-profile.md) | done* |
| Neo4j graph visualization | [`GraphPage.tsx`](app/frontend/src/pages/GraphPage.tsx) (ACL subgraph SVG) · [`docs/getting-started/SETUP.md`](docs/getting-started/SETUP.md) (Browser `:30474`) · [`demo_graph.cypher`](app/scripts/demo_graph.cypher) · [`ADR-003`](architecture/adr/ADR-003-graph-db.md) | done |
| Load report: RPS and latency | [`docs/quality/load-report.md`](docs/quality/load-report.md) · [`docs/load-testing/load/`](docs/load-testing/load/) | done |

\* Desktop evidence is Ollama in Loki/Tempo. Without NVIDIA, the vLLM **runtime is not verified** ([`vllm-profile`](docs/infra/serving/vllm-profile.md)).

| Summary | Status |
| ------- | ------ |
| Git monorepo | done |
| ADD | done |
| Demo & Load | load done; video not provided |

---

## Additional functionality (beyond the form)

Features of the learning MVP beyond the submission form. They are useful for the demo but are **not** part of the three sections above.

| Area | What exists | Evidence / code |
| ---- | ----------- | --------------- |
| Closed LLM perimeter | MOCK / Ollama / vLLM only, no SaaS | [ADR-001](architecture/adr/ADR-001-llm-serving.md) |
| GraphRAG on/off | verifiable product→policy path | `pytest tests/test_rag_graph_on_off.py` |
| RAG evaluation | golden-set gate in CI + optional local LLM judge (DeepEval) | [docs/quality/evaluation.md](docs/quality/evaluation.md) |
| Semantic cache | calibrated threshold, per-document invalidation | [docs/quality/evaluation.md](docs/quality/evaluation.md) |
| ACL / security | secret deny, cache revoke, asset ACL, path traversal | `tests/test_acl.py`, `tests/test_sec_*` |
| Cluster hardening | Restricted pods, default-deny network, Kyverno admission | [docs/infra/k8s/k8s-hardening.md](docs/infra/k8s/k8s-hardening.md) |
| LangGraph | state machine, not ReAct | `kp/agent/graph.py` |
| Frontend | Chat, Graph, Labels, Ops, LLM settings | `app/frontend/` |
| Hybrid desktop | K8s data plane + Compose LLM/obs | `app/scripts/hybrid/` |
| Observability LGTM | Grafana / Prometheus / Loki / Tempo | [ADR-006](architecture/adr/ADR-006-observability.md) |
| Model Card / SRE / Setup | ops documentation | [docs/](docs/) |
| Label OCR | local RapidOCR (PaddleOCR models), or MOCK by default | [ADR-007](architecture/adr/ADR-007-multimodal-labels.md) |
| Demo auth | Bearer roles (not an IdP), the default | `DEMO_AUTH_ENABLED` |
| Real login | Keycloak and a Go BFF: tokens stay server-side, the API validates each one. Optional | [ADR-010](architecture/adr/ADR-010-bff-auth.md) |
| Secrets | Vault through External Secrets Operator, with rotating PostgreSQL credentials (optional) | [docs/infra/secrets.md](docs/infra/secrets.md) |
| Background ingest | Celery jobs for document catalogs, with per-document failure reporting | [ADR-008](architecture/adr/ADR-008-sync-async-cache.md) |
| Agent manifest & registry | Declarative YAML agents + `/v1/agents` API; GraphRAG + label reference agents | [ADR-011](architecture/adr/ADR-011-agent-manifest-registry.md) · [docs/agent-platform/agents.md](docs/agent-platform/agents.md) · `tests/test_agent_registry.py` |
| GenAI gateway (LiteLLM) | Optional `LLM_GATEWAY=litellm`; default remains direct MOCK/Ollama/vLLM | [ADR-012](architecture/adr/ADR-012-genai-gateway.md) · [docs/agent-platform/genai-gateway.md](docs/agent-platform/genai-gateway.md) |
| Feature flags / kill-switch | Flagd definitions + in-memory/OFREP evaluator; emergency agent stop | [ADR-013](architecture/adr/ADR-013-feature-flags.md) · [docs/agent-platform/feature-flags.md](docs/agent-platform/feature-flags.md) |

### Current state vs plan (additional functionality)

Agent-platform evolution (manifest/registry, LiteLLM gateway, Flagd, AG-UI, HITL, MLflow): **[docs/agent-platform/roadmap.md](docs/agent-platform/roadmap.md)** · request path: **[docs/agent-platform/genai-gateway.md](docs/agent-platform/genai-gateway.md)**. MCP and one A2A slice: **[phase-8 evidence](docs/agent-platform/phase-8-evidence.md)**. AG-UI is not added. Demo video is **out of scope** (none in the repo).

| Area | Now | Plan |
|------|-----|------|
| Auth | Demo Bearer by default; optional bundled Keycloak with a Go BFF | Corporate IdP |
| LLM desktop | Ollama `qwen2.5:0.5b` | — |
| LLM submission | vLLM AWQ profile | runtime on a GPU |
| LLM gateway | `LLM_GATEWAY=direct` default; optional LiteLLM `gateway-local` (**verified** on desktop proxy + mock aliases) | Multiprovider live cloud and Ollama-primary behind proxy remain **not verified** until exercised |
| Agent control plane | Manifest + registry; GraphRAG, `engineering-policy-reviewer`, and `supplier-policy-evidence-reviewer` (MOCK unit tests). Flagd kill-switch fails closed when Flagd is unreachable (unit-tested). Live Flagd and live ADK model tool-calling are **not verified**. Phase 7: allowlisted spans and feedback CLI ([phase-7-evidence](docs/agent-platform/phase-7-evidence.md)). Phase 8: MCP and A2A default off, protocol-tested ([phase-8-evidence](docs/agent-platform/phase-8-evidence.md)). Live Grafana ops panels and real judge scores **not verified** | AG-UI — not added |
| Embeddings | MOCK (CI) / LOCAL e5-small | Offline weights path |
| OCR | RapidOCR on CPU; MOCK by default | Accuracy measured on real label photos |
| Secrets | Chart values by default; Vault + ESO optional | Verify rotation on a live cluster |
| Session memory | LangGraph checkpoints in PostgreSQL ([ADR-004](architecture/adr/ADR-004-orchestration.md)). ADK sessions are in-process and are not those checkpoints. Agent-run resume is a new worker attempt at the approval boundary ([ADR-015](architecture/adr/ADR-015-durable-agent-runs-and-approval.md)) | Retention policy; ADK cannot resume a model turn |

---

## Run modes

| Mode | STORE | LLM | Embeddings | Cache | When |
|------|-------|-----|------------|-------|------|
| CI / unit | memory | MOCK | MOCK | off | `pytest` |
| Desktop hybrid | memory/live | OLLAMA | MOCK/LOCAL | off default | `make demo`, with real login |
| Submission | live strict | VLLM | LOCAL e5-small | off default | [vllm-profile](docs/infra/serving/vllm-profile.md) |

**vLLM GPU:** without NVIDIA, the configuration is static and its status is **"runtime not verified"**.

## Hardware / models

Calculations: **[docs/quality/capacity-planning.md](docs/quality/capacity-planning.md)**.

| Component | Default |
|-----------|---------|
| Chat desktop | Ollama `qwen2.5:0.5b` |
| Chat submission | `Qwen/Qwen2.5-1.5B-Instruct-AWQ` via vLLM (AWQ, ctx 4096) |
| Embeddings | `intfloat/multilingual-e5-small` (384) or MOCK |
| OCR | MOCK, or `OCR_PROVIDER=RAPIDOCR` for local recognition |

## Repository structure

| Path | Contents | Link to the form |
| ---- | -------- | ---------------- |
| [`app/infra/`](app/infra/) | Compose + Helm | ≈ `/infra` |
| [`app/backend/`](app/backend/) | Agents + API | ≈ `/backend` |
| [`app/frontend/`](app/frontend/) | UI | additional |
| [`docs/`](docs/) | SETUP, capacity, load-testing, infra | `/docs` |
| [`architecture/`](architecture/) | ADD: C4, ADR, diagrams | ADD |
| [`tools/diagrams/`](tools/diagrams/) | diagram generation from code | additional |
| [`data/`](data/) | runtime object store (not source) | — |

## Architecture from code

Canonical diagrams are built from the implementation (Structurizr, LangGraph, Pyreverse, Helm→KubeDiagrams).

```powershell
python tools/diagrams/build.py --bootstrap
python tools/diagrams/build.py --profile desktop
python tools/diagrams/build.py --profile desktop --check
```

Documentation: **[docs/infra/diagrams/DIAGRAMS.md](docs/infra/diagrams/DIAGRAMS.md)** · SVG: [architecture/diagrams/images/](architecture/diagrams/images/).

## Quick start

Full instructions: **[docs/getting-started/SETUP.md](docs/getting-started/SETUP.md)**.

```powershell
.\app\scripts\hybrid\hybrid-up.ps1
```

```bash
bash app/scripts/hybrid/hybrid-up.sh
cd app/backend && .venv/Scripts/python -m pytest -q   # Windows venv
```

`make demo` runs the platform with real login: open <http://kp.localhost:8088/> and sign in as `guest`, `associate`, `manager` or `compliance`, with the password `kp-demo-<user>`. See [docs/getting-started/SETUP.md](docs/getting-started/SETUP.md#login-in-the-hybrid-mode).

Without login (`make k8s-up`, `make dev-mock` or `KP_AUTH=demo make demo`), the UI has a role switcher and the API accepts demo Bearer roles: `guest` | `associate` | `manager` | `compliance`.

## Known deviations

1. **Monorepo paths:** `app/infra`, `app/backend` instead of root `/infra`, `/backend`.
2. **Observability:** Tempo instead of Jaeger; Ollama logs instead of vLLM (no GPU).
3. **OCR defaults to MOCK:** real local OCR needs `OCR_PROVIDER=RAPIDOCR`, and is tested on generated labels only.
4. **Demo auth by default:** learning Bearer tokens. Real login is optional, and [ADR-010](architecture/adr/ADR-010-bff-auth.md) lists what it has not been verified on.
5. **Vault and ESO:** implemented, but the full flow has not run on a live cluster.
6. **vLLM GPU:** the profile and [benchmark](docs/infra/serving/vllm-profile.md) exist, but no GPU results have been recorded.

## Author

**Eugene Yulov**, Platform Engineer / AI Architect (learning case study).

GitHub: [YuesIt17/yuit-docs-ai-architect-platform](https://github.com/YuesIt17/yuit-docs-ai-architect-platform)
