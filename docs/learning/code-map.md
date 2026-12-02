# Code map

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

Symbols are names in the tree at that commit. Line numbers are omitted on purpose.

## Python API and chat

| Path | Responsibility | Callers / callees | Tests | ADR |
| --- | --- | --- | --- | --- |
| [kp/main.py](../../app/backend/kp/main.py) `create_app` | App wiring, CORS only in demo auth, startup seed, optional checkpointer | Calls `get_container`, `seed_store` | Backend suite | |
| [kp/api/router.py](../../app/backend/kp/api/router.py) | Mounts routers | Included by `create_app` | Route tests via API modules | |
| [kp/api/chat.py](../../app/backend/kp/api/chat.py) `chat` | `POST /v1/chat` | `ChatService.handle` | `tests/test_graphrag.py`, ACL tests | ADR-004 |
| [kp/application/chat.py](../../app/backend/kp/application/chat.py) `ChatService` | Cache, admission, runtime invoke, audit | `require_agent`, `_invoke_runtime`, `_authorize_cached_sources` | `tests/test_sec_cache_acl.py`, `tests/test_acl.py` | ADR-005, ADR-008 |
| [kp/deps.py](../../app/backend/kp/deps.py) `AppContainer` | Process-wide dependencies | Used by routes | | |
| [kp/agent/graph.py](../../app/backend/kp/agent/graph.py) `KnowledgeAgent` | Fixed graph | Store, `LLMClient`, guards | `tests/test_graphrag.py` | ADR-004 |
| [kp/security/rbac.py](../../app/backend/kp/security/rbac.py) `can_access`, `resolve_principal` | Role clearance | Chat, fence, streaming revoke | `tests/test_acl.py` | ADR-005 |

## Agents, runs, interop

| Path | Responsibility | Tests | ADR |
| --- | --- | --- | --- |
| [kp/agents/registry.py](../../app/backend/kp/agents/registry.py) `AgentRegistry` | Load manifests, deny role, kill switch | `tests/test_agent_registry.py` | ADR-011 |
| [kp/agents/runtime.py](../../app/backend/kp/agents/runtime.py) | LangGraph, ADK, and fixed product entrypoints | ADK and product tests | ADR-014, ADR-021 |
| [kp/agents/adk/reviewer.py](../../app/backend/kp/agents/adk/reviewer.py) | Read-only policy reviewer | `tests/test_adk_reviewer.py` | ADR-014 |
| [kp/runs/models.py](../../app/backend/kp/runs/models.py) `TRANSITIONS`, `assert_transition` | Legal run statuses | `tests/test_agent_runs.py` | ADR-015 |
| [kp/runs/service.py](../../app/backend/kp/runs/service.py) `RunService` | Create, approve, reject, cancel | `tests/test_agent_runs.py` | ADR-015 |
| [kp/runs/postgres.py](../../app/backend/kp/runs/postgres.py) `claim` | Lease and compare-and-swap | `tests/test_agent_runs_postgres.py` | ADR-015 |
| [kp/api/agent_runs.py](../../app/backend/kp/api/agent_runs.py) | `/v1/agent-runs` | Run tests | ADR-015 |
| [kp/interop/a2a_client.py](../../app/backend/kp/interop/a2a_client.py) `delegate_supplier_evidence` | One A2A delegation | `tests/test_phase8_a2a.py` | ADR-016 |
| [kp/interop/mcp_server.py](../../app/backend/kp/interop/mcp_server.py) | Read-only MCP tool | `tests/test_phase8_mcp.py` | ADR-016 |

## Streaming and stores

| Path | Responsibility | Tests | ADR |
| --- | --- | --- | --- |
| [kp/streaming/pipeline.py](../../app/backend/kp/streaming/pipeline.py) `KnowledgeStream` | Optional write path. `revoke_document` | `tests/test_phase9_streaming.py` | ADR-017 |
| [kp/streaming/relay.py](../../app/backend/kp/streaming/relay.py) `Relay.run_once` | Bounded publish of unpublished rows | Phase 9 tests | ADR-017 |
| [kp/streaming/consumer.py](../../app/backend/kp/streaming/consumer.py) `Consumer.handle_one` | Apply, duplicate, stale, quarantine, crash-before-commit | Phase 9 and 10 tests | ADR-017, ADR-018 |
| [kp/streaming/fence.py](../../app/backend/kp/streaming/fence.py) `authorize_streaming_read` | Version match plus ACL | Phase 9 tests | ADR-017 |
| [kp/streaming/store.py](../../app/backend/kp/streaming/store.py) | Memory and Postgres outbox | Phase 9 Postgres tests when DSN is set | ADR-017 |
| [kp/infrastructure/neo4j_graph.py](../../app/backend/kp/infrastructure/neo4j_graph.py) `graph_resolve_doc_ids` | Name match and one hop | `tests/test_graph_subgraph.py` | ADR-003 |
| [kp/infrastructure/qdrant_vectors.py](../../app/backend/kp/infrastructure/qdrant_vectors.py) `search` | ACL filter then post-filter | RAG tests | ADR-002 |
| [kp/repositories/protocols.py](../../app/backend/kp/repositories/protocols.py) `KnowledgeStoreProtocol` | Store port | | |
| [kp/worker.py](../../app/backend/kp/worker.py) `ingest_documents` | Job ingest. Write-through when streaming is off | `tests/test_jobs.py` | |

SQL: [001_agent_runs.sql](../../app/backend/kp/runs/migrations/001_agent_runs.sql), [001_streaming_knowledge.sql](../../app/backend/kp/streaming/migrations/001_streaming_knowledge.sql), [app/infra/postgres/init.sql](../../app/infra/postgres/init.sql). The init outbox is not the streaming_knowledge outbox (ADR-017).

## Go BFF

| Path | Responsibility | Tests |
| --- | --- | --- |
| [cmd/bff/main.go](../../app/bff/cmd/bff/main.go) | Process entry | |
| [internal/server/server.go](../../app/bff/internal/server/server.go) `PublicHandler` | `/auth/*`, unauthenticated auth-mode, authenticated `/api/` | `server_test.go` |
| [internal/auth/auth.go](../../app/bff/internal/auth/auth.go) `Authenticate` | Session and CSRF | auth tests in that package |
| [internal/proxy/proxy.go](../../app/bff/internal/proxy/proxy.go) `Allowed`, header strip | Forwards `/api` and replaces `Authorization` | proxy tests |
| [internal/session/store.go](../../app/bff/internal/session/store.go) | Encrypted session, `fmt.Errorf` with `%w` | `store_test.go` |

ADR-010.

## TypeScript

| Path | Responsibility |
| --- | --- |
| [src/api/client.ts](../../app/frontend/src/api/client.ts) | `RoleKey`, `chat`, `chatStream` (`meta` and `final`), demo bearer versus CSRF |
| [src/pages/ChatPage.tsx](../../app/frontend/src/pages/ChatPage.tsx) | Chat screen |
| [src/state/AppContext.tsx](../../app/frontend/src/state/AppContext.tsx) | Shared UI state |
| [src/main.tsx](../../app/frontend/src/main.tsx) | Browser entry |

No frontend test runner is recorded in `.github/workflows/quality.yml`. Do not claim UI tests passed.

## Products and eval

| Path | Responsibility | Tests |
| --- | --- | --- |
| [kp/products/dispatch.py](../../app/backend/kp/products/dispatch.py) | Fixed product functions | `tests/test_productization.py` |
| [kp/products/engineering/autoreview.py](../../app/backend/kp/products/engineering/autoreview.py) `review_spec` | Deterministic spec score | product tests |
| [evals/run_eval.py](../../app/backend/evals/run_eval.py) | Golden-set gate | `tests/test_evals.py` |

Helm chart: [Chart.yaml](../../app/infra/helm/knowledge-platform/Chart.yaml). Observability: [kp/observability/spans.py](../../app/backend/kp/observability/spans.py).
