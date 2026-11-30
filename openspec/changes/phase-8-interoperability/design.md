# Design: Phase 8 interoperability

## Topology

```text
caller (API or ADK process)
  |  HS256 bearer, audience mcp-knowledge or a2a-retail
  |-- MCP Streamable HTTP  --> svc-mcp-knowledge :8091 /mcp
  |-- A2A JSON-RPC 1.0     --> svc-langgraph-retail :8092
svc-adk-reviewer :8093
  POST /internal/supplier-review   (not a public agent API)
  delegates to svc-langgraph-retail when A2A_DELEGATION_ENABLED=true
```

Public callers still use `POST /v1/agents/{id}/invoke`. The internal ADK port exists so the reviewer process is distinct from the LangGraph process.

## Trust

| Input | Trusted as |
| --- | --- |
| Authenticated platform principal | Role and user id for a minted token |
| Bearer audience, scope, service id, expiry, jti | Remote authorization |
| Tool arguments | Query text and a limit from 1 to 3 only |
| Agent Card | Discovery. URLs that differ in origin are rejected |
| Document text and model prose | Untrusted data. Citations come from tool rules |
| Tenant claim or A2A tenant context | Unsupported. Denied. Not an isolation boundary |
| Traceparent | Correlation only |

Effective permission is the token role, intersected with the tool role set `{category_manager, compliance_officer}`, intersected with the document ACL.

## Fail closed

- MCP or A2A disabled: local path, no network.
- MCP or A2A enabled and the call fails, times out, or is cancelled: `unavailable`, `denied`, or `cancelled`, with `documents: []`. No local fallback.
- Duplicate A2A `message_id`: the evidence graph runs once. The SDK may still allocate a task.
- Inflight A2A cap: 4.

## Registry

`APPROVED_ADK_TOOLS` remains `{lookup_engineering_policy}`. The supplier entrypoint is a second closed binding, `delegate_supplier_evidence`. API registration still rejects an arbitrary entrypoint.
