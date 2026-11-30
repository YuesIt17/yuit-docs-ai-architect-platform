# ADR-016: MCP and A2A interoperability slice

## Status

Accepted

## Context

The platform already invokes LangGraph GraphRAG and one in-process Google ADK reviewer through the same HTTP contract. Phase 8 needs one read-only remote tool and one cross-runtime evidence lookup without a second public API, a workflow engine, or a claim that the role system is multi-tenant.

Official SDKs pinned in `app/backend/uv.lock`: MCP Python SDK 2.3 (protocol 2026-07-28, with the 2025 initialize handshake) and a2a-sdk 1.4 (A2A spec 1.0 JSON-RPC).

## Selection criteria

- A real protocol handshake, not an in-process function named after the protocol
- Caller identity on each request, distinct from the parent process
- Fail closed: remote failure does not fall back to a wider local search
- No new public response fields and no new gateway

## Options

| Option | Pros | Cons |
| --- | --- | --- |
| **Streamable HTTP MCP + A2A 1.0 JSON-RPC** | Per-request bearer, local processes, SDK routes for the card and JSON-RPC | Session manager must be started; stdio cannot separate a forged client token from the parent |
| MCP over stdio | Simple local spawn | The spawned server shares the parent environment; a forged bearer is not a distinct client |
| Generic REST wrappers | Familiar | Does not satisfy the protocol proof |
| Follow Agent Card URLs | Dynamic discovery | A card is public metadata and must not choose the network target |

## Decision

Use Streamable HTTP for `lookup_knowledge` and A2A 1.0 JSON-RPC for one supplier-evidence task.

- Remote routes are process settings, default off: `MCP_KNOWLEDGE_ENABLED` and `A2A_DELEGATION_ENABLED`. They are not Flagd flags.
- The engineering reviewer keeps the in-process lookup unless MCP is enabled. There is no fallback when the remote call fails.
- The supplier reviewer uses an in-process LangGraph evidence graph over synthetic fixtures unless A2A is enabled. That graph is not the Neo4j GraphRAG chat graph and does not replace `graphrag-chat`.
- Delegation is HS256 JWT, issuer `kp-interop`, audiences `mcp-knowledge`, `a2a-retail`, and `adk-reviewer`. The role comes only from the already authenticated principal. Tokens expire, bind audience and service id, and are consumed once on the privileged call. The replay cache is process-local. This is a demo signer, not a production identity provider.
- A non-empty tenant claim, or a non-empty A2A tenant context, is rejected. Full cross-tenant isolation is not implemented.
- The client calls only the configured URL. Every card interface URL must be the same origin and `JSONRPC`. The card itself is unauthenticated.
- Supported A2A operations are card discovery, message send, task read, and best-effort cancel before a terminal state. Cancellation is not exactly-once. A timeout is not retried. One connection failure may be retried once with a new token and the same message id.
- Helm is unchanged. An opt-in Compose profile `interop` is documented and was not started in the Phase 8 evidence run.

## Consequences

- `mcp` and `a2a-sdk` are runtime dependencies, so the API image can start the three processes. Ordinary local calls do not need the remote flags.
- Protocol tests prove MOCK-routed tool choice plus real MCP and A2A messages. They do not prove live model tool selection.
- A task id that happens to contain the marker `sk-` is rejected by the existing telemetry allowlist. SDK task ids are UUIDs and do not use that prefix.
