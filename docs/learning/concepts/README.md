# Concept index

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

Each concept has a prerequisite, a reason it is here, an alternative the repo did not take, an invariant, a code anchor, a test, an external doc, and one question. Official links are the public docs for the library. The pinned version is `app/backend/uv.lock` or `app/bff/go.mod`. If those disagree with a tutorial, trust the lockfile and the code.

## Track index

| Track | Start with | If the repo has no example |
| --- | --- | --- |
| Python | Dependency injection, async IO, typed contracts | |
| Go | Typed contracts, concurrency | Do not invent a worker pool. The BFF uses `context` and `errors.Is` |
| TypeScript | Typed contracts | SSE events are strings in `chatStream`, not a discriminated union yet |
| SQL and data | Transactions, idempotency, leases | |
| AI systems | Graph traversal, vector search, observability | |
| Platform | Concurrency bounds, observability | Helm is a chart, not a running cluster in the phase 12 note |
| Algorithms | Graph traversal, the state machine in `TRANSITIONS` | Dynamic programming is not used on these paths. A standalone lab is below |

## Transactions

- **Prerequisite:** a single writer and a crash in the middle of two writes.
- **Why:** a document head and its outbox row must appear together.
- **Alternative:** write the graph first and publish later. A crash then drops the event or publishes a lie.
- **Invariant:** `publish_upsert` / `publish_revoke` write the head and the event in one store operation. The memory store does this under its own lock. The Postgres store uses a connection transaction. Read `_write_head_and_event` before describing isolation.
- **Code:** `kp/streaming/store.py`. **Test:** `tests/test_phase9_streaming.py` (the failure-injection case in the phase 9 matrix). **Doc:** PostgreSQL transaction docs.
- **Self-check:** What stays unchanged if the store raises before commit?

## Idempotency

- **Prerequisite:** at-least-once delivery.
- **Why:** the relay can publish and crash before `mark_published`. The consumer can see an event twice.
- **Alternative:** exactly-once processing. Not claimed. ADR-017 says at-least-once, single node.
- **Invariant:** `handle_one` returns `duplicate` when `already_applied` is true, and does not stage again. Run creates that pass an idempotency key return the same run where `RunService` implements that. Read `create` rather than assuming every POST is idempotent.
- **Code:** `Consumer.handle_one`, `RunService.create`. **Test:** phase 9 duplicate case, `tests/test_agent_runs.py`. **Doc:** the outbox section of ADR-017.
- **Self-check:** Which return string means "already applied" versus "older version"?

## Leases and fencing

- **Prerequisite:** two workers and a clock.
- **Why:** a crashed worker must not commit after a new worker has taken the run.
- **Alternative:** a single leader lock with no token. A paused worker can still write.
- **Invariant:** `claim` sets `lease_owner`, `lease_token`, and `lease_expires_at`. Updates that require the lease go through `_check_cas`. A mismatch fails. Status edges still have to be in `TRANSITIONS`.
- **Code:** `kp/runs/postgres.py`. **Test:** `tests/test_agent_runs_postgres.py`. **Doc:** ADR-015.
- **Self-check:** What is the difference between an expired lease and an illegal transition?

## Concurrency

- **Prerequisite:** a batch loop and a shared bus.
- **Why:** one relay pass should not nest without a bound.
- **Alternative:** unbounded threads per document.
- **Invariant:** `Relay.run_once` stops at `max_batches` or the time budget. `ConcurrencyGate.acquire_nowait` raises `BoundExceeded` when it cannot enter. The BFF does not fan out chat with extra goroutines in `PublicHandler`. Session refresh locking is in `session/store.go` (`lock`). Race tests exist for the session store. Do not describe a channel pipeline that is not in the file.
- **Code:** `kp/streaming/bounds.py`, `relay.py`, `app/bff/internal/session/store.go`. **Test:** phase 9 bound cases, `store_test.go`. **Doc:** Go memory model, only for the BFF tests that use `-race`.
- **Self-check:** What happens when `acquire_nowait` fails inside `run_once`?

## Graph traversal

- **Prerequisite:** documents linked to entities.
- **Why:** a question about an allergen should find the governing document, not only a vector neighbor.
- **Alternative:** vector search only. The graph can be turned down. See `tests/test_rag_graph_on_off.py`.
- **Invariant:** `graph_resolve_doc_ids` loads up to 500 entity names, keeps names that occur in the query, then one hop along `HAS_ALLERGEN` or `GOVERNS`. ACL filters documents before ids return. This is not a shortest-path call and not a GDS algorithm. The 500 cap is in the Cypher `LIMIT`.
- **Code:** `Neo4jGraph.graph_resolve_doc_ids`. **Test:** `tests/test_graph_subgraph.py`. **Doc:** ADR-003.
- **Self-check:** Why can a second query per matched entity dominate the cost inside that cap?

## Vector search

- **Prerequisite:** chunk embeddings.
- **Why:** lexical entity match misses paraphrases.
- **Alternative:** the in-memory store used in tests when Qdrant is down.
- **Invariant:** `QdrantVectorStore.search` builds an ACL filter, queries, then post-filters. The method does not set an HNSW parameter. Do not claim a specific ANN algorithm from this file. Embeddings are `kp/infrastructure/embeddings.py`. MOCK embeddings are not a quality result.
- **Code:** `qdrant_vectors.py` `search`. **Test:** `tests/test_graphrag.py`. **Doc:** Qdrant query filter docs for the client version in `uv.lock`.
- **Self-check:** Why is the post-filter still there if the query filter ran?

## Async IO

- **Prerequisite:** an HTTP handler that waits on a model.
- **Why:** `chat` and `synthesize` are async so the event loop can interleave other requests. Blocking the loop would stall them.
- **Alternative:** a thread per request. Not the FastAPI path used here.
- **Invariant:** `KnowledgeAgent.synthesize` and `ChatService.handle` are `async def`. The streaming relay and the run worker are synchronous loops in their modules. Do not await them from a domain entity. The BFF uses `context.Context` deadlines (`readyz` uses 2 seconds) rather than Python async.
- **Code:** `graph.py`, `application/chat.py`, `server.go`. **Test:** any async pytest that calls `handle`. **Doc:** Python `asyncio` docs. FastAPI docs for `async def` versus `def`.
- **Self-check:** Name one function on the chat path that is async and one worker loop that is not.

## Dependency injection

- **Prerequisite:** tests that swap the store and the model.
- **Why:** routes should not construct Neo4j clients.
- **Alternative:** globals for each client. The container is still a process singleton (`get_container`). Per-request model routing must not live in a mutable singleton. The roadmap says shared mutable per-request routing was removed.
- **Invariant:** `AppContainer` holds the store, llm, cache, and agent. Routes take it from `container_dep`. `KnowledgeStoreProtocol` is the port the agent can depend on.
- **Code:** `kp/deps.py`, `kp/repositories/protocols.py`. **Test:** fixtures in `tests/` that build a container. **Doc:** the engineering standards page.
- **Self-check:** What would break if `graph.py` constructed a Qdrant client itself?

## Typed contracts

- **Prerequisite:** three languages at the edge.
- **Why:** a field rename in Python silently breaks the UI and the BFF.
- **Alternative:** untyped JSON everywhere. The chat response would still parse until a field is missing.
- **Invariant:** Pydantic models at the API (`ChatRequest`, `ChatResponse`). TypeScript `ChatResponse` is hand-written, not generated, in `client.ts`. Go session types are structs in `session/store.go`. Errors in Go wrap with `%w`. Python registry errors are exception types, mapped by `http_from_registry`. There is no shared OpenAPI-generated package in the tree. Do not claim one.
- **Code:** `kp/domain/schemas.py`, `client.ts`, `session/store.go`. **Test:** API tests that parse the response model. BFF `server_test.go`. **Doc:** Pydantic model docs. TypeScript handbook on object types.
- **Self-check:** Where would a new response field have to change by hand?

## Observability

- **Prerequisite:** a failure you cannot reproduce from logs that lack an id.
- **Why:** admission, retrieval, and the gateway fail differently.
- **Alternative:** print statements. They do not cross the BFF.
- **Invariant:** spans go through `kp/observability/spans.py`. The API exposes Prometheus when `prometheus_enabled` is set. The BFF admin port exposes `/metrics` and is not on the public mux. Attributes must stay on the allowlist. Phase 7 records unit span tests. Live Grafana rendering is separately marked in that evidence file.
- **Code:** `spans.py`, `app/bff/internal/obs/obs.go`. **Test:** `tests/test_phase7_telemetry.py`, `tests/test_phase8_telemetry.py`. **Doc:** `docs/agent-platform/operational-visibility.md`.
- **Self-check:** Why is document text a bad span attribute even when it would make debugging easier?

## Standalone algorithm lab

Not used by the product. For interview practice only.

Write a function that returns the first `k` unique strings from a stream, in order, using a set and a list. State time and extra memory. Then name the production structure that is the same idea: the registry's id map, or the `seen` set inside `graph_resolve_doc_ids`. Do not add this function to `app/`.
