---
name: rag-graphrag
description: >-
  Traces Coraium retrieval from the LangGraph nodes through Neo4j and Qdrant
  ACL filters. Use when changing retrieval, citations, or the chat answer path.
paths:
  - "app/backend/kp/agent/graph.py"
  - "app/backend/kp/repositories/**/*.py"
  - "app/backend/kp/infrastructure/neo4j_graph.py"
  - "app/backend/kp/infrastructure/qdrant_vectors.py"
---

# RAG and GraphRAG

`graph_retrieve` calls the store. `Neo4jGraph.graph_resolve_doc_ids` matches entity names and follows one hop of `HAS_ALLERGEN` or `GOVERNS`, then filters documents with ACL. That is name match plus one hop, not a claim of a shortest-path algorithm.

`QdrantVectorStore.search` applies an ACL filter and then a defensive post-filter. The adapter does not set an index algorithm in this file. Do not claim HNSW unless the client call or the pinned Qdrant docs for this version show it.

Cache hits re-check ACL in `ChatService._authorize_cached_sources`.

Tests: `tests/test_graphrag.py`, `tests/test_acl.py`, `tests/test_rag_graph_on_off.py`.

## Stop

Do not drop the post-filter. Do not return citations when `acl_decision` is not allow.
