---
name: python-engineering
description: >-
  Implements bounded Python changes in the Coraium backend using the existing
  FastAPI layering, Pydantic boundaries, and pytest. Use when editing app/backend
  Python, kp packages, pipelines, or evals.
paths:
  - "app/backend/**/*.py"
  - "sdk/python/**/*.py"
---

# Python engineering

Standards: [engineering/README.md](../../../docs/agent-platform/engineering/README.md). Global commands stay in `AGENTS.md`.

## Procedure

1. Keep API adapters, use cases, and domain types apart. Domain code does not import FastAPI.
2. Use Pydantic at the transport or config edge. Use `Protocol` only when a second implementation already exists, as `KnowledgeStoreProtocol` does.
3. Preserve async boundaries. Do not hide network I/O in a domain helper.
4. Match local style. Ruff is the linter.
5. Add or extend a pytest near the behavior. Cover a denial or failure path.

## Anchors

- Wiring: `app/backend/kp/deps.py` `AppContainer`
- Chat use case: `app/backend/kp/application/chat.py` `ChatService`
- Graph: `app/backend/kp/agent/graph.py` `KnowledgeAgent`

## Verify

From `app/backend`: `.venv/Scripts/python.exe -m ruff check .` and the smallest pytest module that covers the edit. Record the result. CI is Python 3.12. A local 3.14 run is not a CI run.

## Stop

No new dependency without `uv lock` and human approval. No live migration. No secret fixtures that look real.

## Example

`/python-engineering` while fixing `ChatService._authorize_cached_sources`. Test with `tests/test_acl.py` or the cache ACL test that already exists. Do not rewrite the graph.
