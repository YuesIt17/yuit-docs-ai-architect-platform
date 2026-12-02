# Journey: chat and GraphRAG

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

Default answer path. Streaming knowledge is not on this path unless a caller wires `KnowledgeStream`. Labels below say what the code does. Live model and live Neo4j or Qdrant results are in the evidence files, not in this trace.

## Sequence

1. `POST /v1/chat` hits `chat` in `kp/api/chat.py`.
2. `principal_dep` builds a `Principal` (`resolve_principal` in `kp/security/rbac.py`). Demo auth uses the bearer role. OIDC uses the verifier when configured.
3. `ChatService.handle` looks up the semantic cache. A hit still calls `_authorize_cached_sources` and `output_guard`.
4. On a miss, `require_agent` checks the registry (manifest, role, kill switch, entrypoint).
5. `_invoke_runtime` runs `KnowledgeAgent`. `_build` orders `guard_input` → `route` → (`contextualize` → `graph_retrieve` → `vector_retrieve` → optional `refine_retrieve` → `synthesize`) → `guard_output` → `commit_turn`.
6. `graph_retrieve` uses the store. The Neo4j adapter's `graph_resolve_doc_ids` is name match plus one hop, then ACL on documents. The Qdrant adapter's `search` filters before top-k and post-filters.
7. `synthesize` calls `LLMClient`. MOCK is the usual test provider.
8. `_finish_turn` audits and may fill the cache only when `acl_decision` is allow and the turn is not degraded.

## State

`AgentState` in `kp/agent/state.py` carries the message, route, citations, and guard flags. `thread_id` is `{role}:{user_id}:{session_id}` so a reused session id does not read another principal's turns. That binding is in `ChatService.thread_id`. A LangGraph checkpointer is attached only when Postgres session memory is configured (`uses_postgres` in `main.py`). That checkpoint is not an agent-run row.

## Contracts

Request and response models are `ChatRequest` and `ChatResponse` in `kp/domain/schemas.py`. The UI mirror is `ChatResponse` in `app/frontend/src/api/client.ts`. Citations include `doc_id` and `classification`.

## Failure

| Case | Behavior in code | Evidence class |
| --- | --- | --- |
| Input guard rejects | Route `blocked`, no retrieval | Unit tests around guards |
| Role cannot see a document | `can_access` false. Cache hit treated as miss | `tests/test_acl.py`, `tests/test_sec_cache_acl.py` |
| Weak citations and refine enabled | One `refine_retrieve` when scores are all under 0.25 or citations are empty, capped by `retrieval_refine_max` | Read `_after_vector`. Do not assume refine is on. The setting defaults in `config.py` |
| Gateway or model error | Degraded turn, citations cleared on marked mocks | See phase 4 evidence. Live Ollama behind the proxy was a separate later note. Read that note before claiming it |

## Exercise

Open `KnowledgeAgent._build`. Without looking at `_after_route`, write down the three route labels. Then read the function and mark which label you missed. Do not edit the file.
