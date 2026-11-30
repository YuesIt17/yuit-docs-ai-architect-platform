# Interoperability runbook (Phase 8)

Remote MCP and A2A routes are off unless the process settings below are set. Local engineering lookup and the in-process supplier graph remain the defaults. This is a demo HS256 signer, not a production identity provider. Helm was not changed.

## When a single LangGraph workflow is enough

Use the existing `graphrag-chat` path, or the in-process supplier graph, when the caller and the documents live in one process. MCP and A2A add a network hop, a token, and a timeout. They are for a separately deployed tool or a second runtime. They are not a better default for a local deterministic lookup.

AG-UI is not part of this slice. The existing SSE chat stream stays the client event contract.

## Signing key

Set `INTEROP_SIGNING_KEY` in the environment of every process that mints or verifies tokens. Use at least 16 characters. Do not use a `sk-` prefix or the canary `canary-token-do-not-log`. Do not commit the value. The same key must be used by the caller and the servers in one local demo. Replay protection is process-local and is lost on restart.

## Start the three processes

From `app/backend`, with the project virtualenv:

```powershell
$env:INTEROP_SIGNING_KEY = "<16+ character demo key>"
$env:OTEL_SDK_DISABLED = "true"
$py = ".\.venv\Scripts\python.exe"

Start-Process $py -ArgumentList "-m","kp.interop.mcp_server","--host","127.0.0.1","--port","8091"
Start-Process $py -ArgumentList "-m","kp.interop.a2a_server","--host","127.0.0.1","--port","8092","--public-url","http://127.0.0.1:8092"
$env:OTEL_SERVICE_NAME = "kp-adk-reviewer"
$env:A2A_DELEGATION_ENABLED = "true"
$env:A2A_RETAIL_URL = "http://127.0.0.1:8092"
Start-Process $py -ArgumentList "-m","kp.interop.adk_service","--host","127.0.0.1","--port","8093"
```

Expected health:

```powershell
Invoke-RestMethod http://127.0.0.1:8091/health   # service_id svc-mcp-knowledge
Invoke-RestMethod http://127.0.0.1:8092/health   # service_id svc-langgraph-retail
Invoke-RestMethod http://127.0.0.1:8093/health   # service_id svc-adk-reviewer
Invoke-RestMethod http://127.0.0.1:8092/.well-known/agent-card.json
```

The card is public and is not a credential. Task calls need `Authorization: Bearer`.

To use MCP from the API process as well:

```powershell
$env:MCP_KNOWLEDGE_ENABLED = "true"
$env:MCP_KNOWLEDGE_URL = "http://127.0.0.1:8091/mcp"
```

The URL must end in `/mcp`, and the host must be in `INTEROP_ALLOWED_HOSTS`.

## Public invoke (local supplier graph)

With the API running and the remote flags unset, a category manager can invoke the new agent. The response fields match the existing chat contract.

```powershell
$headers = @{ Authorization = "Bearer manager"; "Content-Type" = "application/json" }
$body = '{"message":"What supplier payment terms apply?","stream":false}'
Invoke-RestMethod -Method Post -Headers $headers -Body $body `
  http://127.0.0.1:8080/v1/agents/supplier-policy-evidence-reviewer/invoke
```

A permitted result cites `sup-pol-002`. The unreleased rebate question cites nothing for a category manager. Compliance can see `sup-pol-003`. Those documents are synthetic.

## Opt-in Compose profile

From `app/infra`, after `INTEROP_SIGNING_KEY` is set in the shell:

```powershell
docker compose --profile interop up --build mcp-knowledge langgraph-retail adk-reviewer
docker compose --profile interop down
```

The card inside Compose advertises `http://langgraph-retail:8092`. A client on the host that expects `127.0.0.1` will reject that origin. Use the process commands above for host-side protocol tests. This profile was not started in the recorded Phase 8 run. Helm remains unchanged and is **NOT_VERIFIED** for these processes.

## Rollback

1. Unset `MCP_KNOWLEDGE_ENABLED` and `A2A_DELEGATION_ENABLED` and restart the API. Calls return to the in-process tools.
2. Stop the three processes, or `docker compose --profile interop down`.
3. Leave the manifest in place. It does not open a network connection while the flags are off. Removing `agents/supplier-policy-evidence-reviewer.yaml` drops the agent from the registry on the next load.

## Local timing sample

Start the MCP server, then from `app/backend`:

```powershell
$env:INTEROP_SIGNING_KEY = "<same demo key>"
.\.venv\Scripts\python.exe -m scripts.interop_bench --samples 30 --mcp-url http://127.0.0.1:8091/mcp --signing-key $env:INTEROP_SIGNING_KEY
```

The script prints p50 and p95 for the local fixture lookup and the MCP call. It does not start a model. Copy the lines into the evidence file for the machine that ran them. Do not reuse another machine's numbers.
