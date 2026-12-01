# ADR-021: Product agents use a deterministic runtime name

## Status

Accepted

## Context

Chat caching treats `adapter.runtime == "langgraph"` as the retail GraphRAG agent. Domain products need admission and, for personal totals, a small LangGraph graph. Marking them `langgraph` would reuse the retail semantic cache.

## Decision

Product manifests declare `runtime: deterministic`. Admission allows only the entrypoints in `APPROVED_DETERMINISTIC_BINDINGS` and their exact builtin tool sets. A product may use LangGraph internally. That does not change the platform runtime name.

## Consequences

A new product needs a binding and a manifest. It does not get the GraphRAG cache. Remote MCP or A2A is still a separate decision.
