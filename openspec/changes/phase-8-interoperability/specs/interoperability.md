# Interoperability requirements

## MCP knowledge lookup

When `MCP_KNOWLEDGE_ENABLED` is false, `lookup_engineering_policy` searches the local engineering fixtures.

When it is true, the reviewer calls `lookup_knowledge` on the configured Streamable HTTP endpoint. The tool schema accepts `query` and `limit` only. The server re-checks the bearer, including replay, inside the tool. A failed call returns no documents and does not search locally.

## A2A supplier evidence

When `A2A_DELEGATION_ENABLED` is false, `delegate_supplier_evidence` runs the in-process supplier graph.

When it is true, the reviewer sends one A2A task to `A2A_RETAIL_URL`. The agent card is fetched with redirects disabled. A card interface on another origin is not called. The result artifact is the evidence JSON. Non-evidence outcomes have an empty document list.

## Onboarding

`supplier-policy-evidence-reviewer` is registered from its manifest and invoked through the existing agent API. The response object uses the existing chat fields.
