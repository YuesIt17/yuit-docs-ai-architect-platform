# Local measurement procedure (Phase 7)

Repeatable laptop measurements. Record **actual** values only. Use **N/A** for unknown cost/usage. Separate MOCK overhead from live inference. No fabricated cloud reservations.

## Environment fields to record

| Field | Example |
| --- | --- |
| Hardware | CPU model, RAM, GPU if any |
| OS | Windows / macOS / Linux + version |
| Python | `python --version` from the project venv |
| Mode | `MOCK` / Ollama / LiteLLM mock / live |
| Commit | `git rev-parse HEAD` |
| Commands | exact shell lines |

## Procedures

### Latency (p50 / p95)

1. Warm the process with 2 discarded requests.
2. Sample N≥20 identical requests (same agent, role, message fixture).
3. Compute p50/p95 from client-side wall times **or** from `rag_latency_ms` / `agent_run_time_to_result_ms` when scraped.
4. Report N, mode, and whether TLS/ingress was in path.

### Model / tool calls

- Count from domain spans (`agent`, `tool`) or ADK stats in the response payload.
- Do not invent token counts; if usage is absent, write **N/A** (do not coerce to 0 on new paths).

### Route / failover

- Exercise marked gateway mock / provider error fixtures (unit).
- Live Ollama-primary behind LiteLLM remains **not verified** until explicitly exercised.

### Cache correctness

- Use existing semantic cache tests and `evals.calibrate_cache` when changing thresholds.

### Token budget / quota simulation

- Local only: configure max tokens on the client; observe truncation/degraded behavior.
- Provider quota simulation without a real provider = document as simulated.

## Phase 8 local versus MCP

`python -m scripts.interop_bench` times one engineering-fixture lookup in process and the same lookup over Streamable HTTP. Record the printed sample count, p50, p95, and failures. It does not start a model. See [phase-8-evidence.md](./phase-8-evidence.md).

## Phase 7 snapshot (this change)

| Metric | Result | Notes |
| --- | --- | --- |
| Backend pytest | see `phase-7-evidence.md` | MOCK |
| Deterministic eval | see evidence | includes Phase 7 promoted ADK case |
| Feedback capture spans | 2 (`agent`, `tool`) | MOCK ADK manager secret withhold |
| Token usage (capture) | N/A | not exported on candidate |
| Live Ollama judge | NOT_VERIFIED | no mandatory cloud; optional local only |
| Compose obs live dashboard render | record in evidence | BLOCKED if obs profile not running |
