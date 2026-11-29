# ADR-014: Second runtime (Google ADK)

## Status

Accepted

## Context

The platform already executes one LangGraph GraphRAG agent through a manifest and a shared chat API. A second orchestrator is only useful if it is a real agent with its own tool boundary, not a second copy of retail retrieval, and if a caller cannot choose an arbitrary Python import.

## Selection criteria

- Keep the GraphRAG graph and the external `ChatResponse` contract
- One read-only tool, enforced on the server
- Local model access through the existing `LLMClient`
- No claim that sessions or checkpoints move between runtimes

## Options

| Option | Pros | Cons |
| --- | --- | --- |
| **In-process ADK adapter** | Same API process and admission path; no new fleet | ADK dependency in the API image |
| Separate ADK service | Stronger process isolation | New deploy and network path before the agent is proven |
| Reimplement the reviewer in LangGraph | No new dependency | Does not exercise a second orchestrator |

## Decision

- `AgentRuntimeAdapter` reports invoke, stream, cancel, and resume only when implemented. LangGraph supports invoke and the existing SSE stream. The ADK reviewer supports invoke only.
- Approved entrypoints are a closed set. The process does not import a user-supplied module path.
- `engineering-policy-reviewer` uses Google ADK with one builtin tool, `lookup_engineering_policy`, over a synthetic policy corpus.
- The ADK model calls `LLMClient`. It does not construct a Gemini or Vertex client.
- ADK sessions stay in an in-process session service. They are not LangGraph checkpoints.
- Gateway failures use the existing degraded answer and carry no citations.

## Consequences

- (+) Two registered agents share discovery, roles, flags, and audit.
- (+) A retrieved document cannot authorize a tool that the callback denies.
- (−) Live model tool-calling through LiteLLM and Ollama is not verified until that Compose path is run.
- (−) Cancel, resume, and ADK streaming are not available.
