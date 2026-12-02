---
name: neo4j-qdrant
description: >-
  Uses the existing Neo4j and Qdrant adapters, including ACL filters and
  single-document updates. Use when editing those adapters or the streaming
  projection that calls them.
paths:
  - "app/backend/kp/infrastructure/neo4j_graph.py"
  - "app/backend/kp/infrastructure/qdrant_vectors.py"
  - "app/backend/kp/streaming/projection.py"
---

# Neo4j and Qdrant

Neo4j: `graph_resolve_doc_ids` and `upsert_document` / `delete_document` in `neo4j_graph.py`. One-hop `HAS_ALLERGEN` and `GOVERNS`.

Qdrant: `search` and `delete_by_doc_id` in `qdrant_vectors.py`. ACL filter before top-k, then a post-filter.

Streaming projection is supposed to update one `doc_id`. Phase 9 recorded in-process writer tests. Live Neo4j and live Qdrant were BLOCKED in that write-up. Do not upgrade the label without a newer evidence row.

## Stop

Do not call `replace_all` or `push_all` from the streaming consumer. Do not disable the ACL filter to debug an empty hit list.
