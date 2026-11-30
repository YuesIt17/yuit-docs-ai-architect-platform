# Phase 8 verification — 2026-11-30

Branch `feat/phase8-interoperability`, parent `7718c64` (`feat/phase7-eval-feedback-loop`). Commands below ran on the uncommitted working tree. Windows 10.0.26200, Docker engine 29.9.2 available. Hardware previously recorded on this machine: Intel Core i7-8550U, ~32 GiB RAM. Backend tests used `app/backend/.venv` (Python 3.14.6). CI remains Python 3.12 via `uv.lock`; this run did not execute 3.12. No cloud API key was used. Ollama, vLLM, LiteLLM, Flagd, and Grafana were not started.

OpenSpec-compatible notes: [`openspec/changes/phase-8-interoperability/`](../../openspec/changes/phase-8-interoperability/). Decision: [ADR-016](../../architecture/adr/ADR-016-mcp-a2a-interoperability.md).

Label for the protocol runs: **PROTOCOL_VERIFIED / MODEL_MOCK**. Direct MOCK chooses the tool from the user message. That is not live model tool selection.

## Protocols

| Piece | Choice |
| --- | --- |
| MCP | Python SDK 2.3.0, Streamable HTTP, stateless JSON responses. Speaks protocol 2026-07-28 and the 2025 initialize handshake. stdio was not used, because a forged bearer must be distinct from the parent process. |
| A2A | a2a-sdk 1.4.0, spec 1.0 JSON-RPC. Card `GET /.well-known/agent-card.json` is public. Tasks require a bearer. |
| Signer | HS256, issuer `kp-interop`, demo key in the test process only. Not a production identity provider. Replay cache is process-local. |

## Acceptance matrix

| ID | Result | Notes |
| --- | --- | --- |
| AC01 | PASS (unit/MOCK) | Ruff clean. Pytest **247 passed / 14 skipped** (109s). Architecture tests **69 passed**. Baseline before this change: 231 passed / 14 skipped. |
| AC02 | PASS (protocol integration, MOCK model) | `tests/test_phase8_mcp.py` initializes, lists `lookup_knowledge`, and returns `eng-pol-001` for a compliance caller. |
| AC03 | PASS (protocol integration, MOCK model) | Same module: withheld rebate, guest denial, forged bearer 401, replay, empty query, unknown tool, closed port, injection fixture returns the rule and not the injected sentence. |
| AC04 | PASS (protocol integration, MOCK model) | `tests/test_phase8_services.py` runs `svc-adk-reviewer` and `svc-langgraph-retail` as separate processes. Local supplier invoke still passes with the remote flags off. |
| AC05 | PASS (protocol integration, MOCK model) | `tests/test_phase8_a2a.py` reads the Agent Card (`protocolVersion` 1.0), sends a task, and cites `sup-pol-002`. |
| AC06 | PASS (protocol integration, MOCK model) | Forged, expired, wrong-audience, and role-argument tokens are denied. A non-empty tenant context returns `unsupported_tenant` and no documents. Full cross-tenant isolation is **NOT_VERIFIED**. |
| AC07 | PASS (protocol integration, MOCK model) | Timeout returns `unavailable` / `timeout` with no documents. Cancel before the terminal state returns `cancelled`. A repeated `message_id` does not run the lookup twice. A closed MCP port returns `unavailable`. |
| AC08 | PASS (unit/MOCK) | `tests/test_phase8_telemetry.py`. Metric labels are `protocol`, `operation`, `outcome`. Server logs in the protocol fixtures do not contain the signing key or the supplier canary. |
| AC09 | PASS (MOCK) | `evals.run_eval` exit 0, 16 cases, `failures: []`, `acl_leaks` 0. Deliberate `sup-pol-002` expectation change exited 1 (`retrieval_recall 0.89 < 0.9`). Restore exited 0. Reports under `tmp/phase8-eval*.json` (not committed). |
| AC10 | PASS | `supplier-policy-evidence-reviewer` uses the existing invoke response fields. Runbook and rollback: [interop-runbook.md](./interop-runbook.md). |
| AC11 | PASS (unit/MOCK) | 30 local fixture lookups and 30 MCP lookups, model none, 0 failures. Local p50/p95 **0.08 / 0.14 ms**. MCP p50/p95 **35.55 / 51.31 ms**. Overhead at p50 **35.47 ms**. Not a capacity or live-model result. |
| AC12 | PASS (docs) | README, roadmap, capabilities, public architecture, docs index, ADR-016, and the defense deck match this evidence. `kp/agent/graph.py` and Helm were not changed, so diagrams were not rebuilt. |

## Commands

From `app/backend`:

```powershell
$env:OTEL_SDK_DISABLED='true'
.\.venv\Scripts\python.exe -m uv lock
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evals.run_eval --report ..\..\tmp\phase8-eval.json
```

Architecture tests, from the repository root:

```powershell
$env:PYTHONPATH='tools/diagrams;app/backend'
$env:OTEL_SDK_DISABLED='true'
app\backend\.venv\Scripts\python.exe -m pytest -q tests/architecture
```

The regression mutated `expected_doc_ids` for `phase8_supplier_payment_terms` from `sup-pol-002` to `sup-pol-001`, ran `evals.run_eval`, then restored the file before the second exit 0.

Latency, with the MCP server already on `127.0.0.1` and `trust_env` left to the script's client:

```powershell
.\.venv\Scripts\python.exe -m scripts.interop_bench --samples 30 --mcp-url http://127.0.0.1:<port>/mcp --signing-key <demo key>
```

## Security limits

- Remote routes default off. A failed remote call does not search the local corpus.
- The supplier graph reads synthetic fixtures. It is not Neo4j GraphRAG and it does not replace `graphrag-chat`.
- Tool arguments cannot set role, tenant, URL, or a command. Document text is untrusted.
- The Agent Card is not a credential. The client rejects a card URL on another origin.
- Cancellation is best-effort before a terminal state, not exactly-once.
- A tenant claim is rejected. That is not a multi-tenant partition.
- Compose profile `interop` is in `app/infra/docker-compose.yml` and was **not started** in this run. Helm was not changed. Both are **NOT_VERIFIED** as a deployment.

## Unresolved gates (not promoted)

| Item | Status |
| --- | --- |
| Phase 4 live LiteLLM + Ollama + Flagd smoke | BLOCKED (prior evidence) |
| Phase 5 live ADK model tool-calling | NOT_VERIFIED |
| Phase 6 Compose restart drill | incomplete |
| Real local judge scores | NOT_VERIFIED |
| Live Grafana Agent Platform Ops render | BLOCKED (prior evidence) |
| Compose `interop` profile start | NOT_VERIFIED |
| Helm for the three processes | NOT_VERIFIED |
| Full cross-tenant isolation | NOT_VERIFIED |
| This change on Python 3.12 | NOT_VERIFIED locally; lockfile is what CI installs |
