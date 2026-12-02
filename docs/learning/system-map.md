# System map

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

Canonical pictures stay in [architecture/docs](../../architecture/docs/README.md) and the generated files under `architecture/diagrams/`. Do not edit those generated files by hand. This page only names boundaries that the code and ADRs support.

## Planes

| Plane | What it decides or stores | Where |
| --- | --- | --- |
| Edge | Browser session, CSRF, which API paths are reachable | `app/bff`, ADR-010. Optional when demo auth is on |
| Admission | Manifest, role, kill switch, approved entrypoint | `kp/agents/registry.py`, `ChatService.require_agent` |
| Answer path | Fixed LangGraph workflow, guards, retrieval, synthesis | `kp/agent/graph.py` |
| Run ledger | Queued work, approval, lease, side effects | `kp/runs/`, ADR-015. Separate from chat checkpoints |
| Knowledge data | Documents, graph, vectors, optional outbox | `kp/repositories`, `kp/infrastructure`, `kp/streaming` |
| Models | MOCK, direct, or LiteLLM alias | `kp/infrastructure/llm.py`, ADR-012 |
| Flags | In-memory or Flagd. Outage fails closed for new runs in unit tests | `kp/infrastructure/feature_flags.py`, ADR-013 |
| Products | Synthetic enterprise, engineering, personal, onboarding slices | `kp/products/`, ADR-021. Not a second platform |

## Entrypoints

| Process | Start | Role |
| --- | --- | --- |
| API | `app/backend/kp/main.py` `create_app` | HTTP, including `/v1/chat`, `/v1/agents`, `/v1/agent-runs`, `/v1/products` |
| Ingest worker | `app/backend/kp/worker.py` `ingest_documents` | Document jobs. Celery when `job_backend` is celery |
| Run worker | `app/backend/kp/runs/worker.py` `main` | Claims the run ledger |
| Streaming worker | `app/backend/kp/streaming/worker.py` `main` | Exits unless `STREAMING_KNOWLEDGE` is on |
| BFF | `app/bff/cmd/bff/main.go` | Public auth routes and `/api/` proxy |
| UI | `app/frontend/src/main.tsx` | React client. Default API base `/api` |
| SDK | `sdk/python/coraium/client.py` | Unpublished client. Phase 16 did not upload it |

`kp/api/router.py` mounts auth, health, llm, agents, agent runs, products, chat, vision, and jobs.

## Deployment modes

| Mode | What the repo shows | What not to claim |
| --- | --- | --- |
| Unit tests | In-memory stores and MOCK models are the default path in tests | A green unit run is not a live cluster |
| Compose | Profiles exist for gateway, flags, llm, streaming, obs, and others. See `docs/agent-platform/phase-4-evidence.md` and `phase-12-evidence.md` | Several live profiles remain BLOCKED or not started in those notes |
| Helm | `app/infra/helm/knowledge-platform/` | Phase 12 rendered a template. It did not install the chart. Docker Desktop CNI does not enforce NetworkPolicy (`docs/infra/k8s/k8s-hardening.md`) |
| vLLM GPU | Profile and docs exist | README and the defense deck: runtime not verified |

## Dependency sketch

The browser calls the BFF or, in demo auth, the API with a role bearer. The API calls the registry, then either `KnowledgeAgent` or a product entrypoint. Retrieval calls Neo4j and Qdrant adapters when those backends are enabled, otherwise the in-memory store. Optional streaming writes Postgres (or the memory outbox) and a bus. The bus may be in-memory or the single-node Kafka profile. Model calls go through `LLMClient`. Flags wrap admission.

Chat session checkpoints (LangGraph, Postgres when configured) are not the agent-run ledger. ADR-004 and ADR-015 keep those stores separate.
