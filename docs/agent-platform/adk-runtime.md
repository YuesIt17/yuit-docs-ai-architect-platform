# ADK engineering-policy reviewer

One Google ADK agent runs beside the existing LangGraph GraphRAG agent. Both are discovered and invoked through `/v1/agents` and `/v1/chat`. GraphRAG's graph is unchanged.

ADR: [ADR-014](../../architecture/adr/ADR-014-adk-runtime.md).

## What it does

`engineering-policy-reviewer` compares a specification question with fictional policy excerpts in [`app/backend/kp/agents/adk/fixtures/`](../../app/backend/kp/agents/adk/fixtures/). The only executable tool is `lookup_engineering_policy`. The tool applies the caller's role clearance and returns document text as untrusted data. Findings and citations are built from the clauses the tool returned. A model request for any other tool is denied in `before_tool_callback` and the tool body does not run.

The ADK model is a local adapter over [`LLMClient`](../../app/backend/kp/infrastructure/llm.py). It does not construct a Gemini or Vertex client. On `LLM_GATEWAY=direct` with MOCK, the lookup query is chosen deterministically from the user message, and the wording step still calls `LLMClient`. That MOCK tool choice is not a live model decision. `chat-default` and `chat-mock` are the only aliases accepted when the process gateway is LiteLLM.

`ChatResponse.answer` is JSON with `findings`, `uncertainty`, `denied_tools`, and `withheld_documents`. `citations` repeat only visible clauses. A gateway failure, empty model text, or a `[degraded:]` / `[gateway-failover]` / `[gateway-mock]` completion returns `degraded: true` and no citations.

## Limits

- Streaming, cancel, and resume are not implemented. `POST /v1/chat` with `stream: true` for this agent returns 501. Invoke forces `stream: false`.
- ADK session state is an in-process `InMemorySessionService` keyed by role, user, and session id. It is not a LangGraph checkpoint and is not migrated.
- The semantic cache is not used for this agent.
- Live LiteLLM, Ollama, and Flagd were not exercised for this agent. See [phase-4-evidence.md](./phase-4-evidence.md).

The first ADK change recorded, on Python 3.14.6: `ruff check .` passed, `pytest -q` reported 197 passed and 6 skipped, and `python -m evals.run_eval` reported `failures: []` with `acl_leaks` 0 on MOCK. Later counts are in [phase-7-evidence.md](./phase-7-evidence.md) and [phase-8-evidence.md](./phase-8-evidence.md).
- The engineering reviewer manifest does not enable MCP. Set `MCP_KNOWLEDGE_ENABLED` only when `svc-mcp-knowledge` is running. A failed remote call does not fall back to the local corpus.
- `supplier-policy-evidence-reviewer` is a second closed ADK binding. Its default tool runs an in-process fixture graph. A2A is off until `A2A_DELEGATION_ENABLED` is set. See [interop-runbook.md](./interop-runbook.md) and [ADR-016](../../architecture/adr/ADR-016-mcp-a2a-interoperability.md).

## Try it

Role `category_manager` or `compliance_officer`. Guest and store associate are denied.

```bash
curl -s -H "Authorization: Bearer manager" \
  -H "Content-Type: application/json" \
  -d '{"message":"Does this specification comply if it adds a direct Gemini client?","stream":false}' \
  http://127.0.0.1:8080/v1/agents/engineering-policy-reviewer/invoke
```

The cited clause is `eng-pol-001`: direct external model clients do not comply. A question about an unreleased supplier contract is withheld from a category manager and visible to a compliance officer.
