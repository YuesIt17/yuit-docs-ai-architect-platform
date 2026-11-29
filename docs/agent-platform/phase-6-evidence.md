# Phase 6 verification — 2026-11-29

Branch `feat/phase6-durable-agent-runs`. Windows, Docker Desktop 4.98.0, engine 29.9.2, Compose v5.6.1. Backend tests used `app/backend/.venv`. No cloud API key was used. Ollama, vLLM, and model-weight downloads were not started.

The ledger is schema `agent_platform`. The worker is `python -m kp.runs.worker`. Celery `kp.ingest_documents` was not changed. Redis is not required for a Postgres run. Drawings of this topology are in [phase-6-system-design.md](./phase-6-system-design.md). Those drawings were not rendered with Mermaid CLI and are not test results.

## Matrix

| Case | Result | Notes |
| --- | --- | --- |
| Memory transitions, auth, approval, idempotency, SSE, injection, kill switch | PASS | `tests/test_agent_runs.py`. Gateway mock text is not accepted as the side effect. |
| Flagd bulk OFREP client | PASS, mock | `tests/test_feature_flags.py` posts to `/ofrep/v1/evaluate/flags`. |
| Postgres crash, fencing, one side-effect row, approve while idle | PASS | `TEST_POSTGRES_DSN=postgresql://kp:kp@localhost:54329/knowledge`. `tests/test_agent_runs_postgres.py`: 8 passed in 10.72s. Database `knowledge` on project `coraium-phase6`, image `postgres:16-alpine`. Redis URL in that test points at a closed port. |
| Compose service list excludes `ollama` and `vllm` | PASS, config review | `docker compose -f docker-compose.yml -f docker-compose.phase6-mock.yml --profile gateway --profile flags config --services` and `docker compose -f docker-compose.phase6.yml config --services`. This is not an egress proof. |
| Flagd bulk evaluation on host port 18016 | PASS | Image `ghcr.io/open-feature/flagd:v0.11.1`. `POST /ofrep/v1/evaluate/flags` returned `kill_switch_agents=false`. The single-flag route did not return a value. |
| API `/health` on host port 18088 | PASS, then not rechecked | Port 8088 was already taken by a local kind control plane, so the stack uses 18088. Health returned `llm_provider=MOCK` before the image was rebuilt. After rebuild `sha256:51bc4f46a3b5b11041764e0a618eb232e0812cd823ab043e336eafa833b044d5`, Docker could not stop the LiteLLM container, and the new API process did not finish starting. |
| Create, approve, worker restart, API restart | NOT COMPLETED | The running API image still had the old Flagd client and returned `agent kill-switch active` (fail closed) for create. The rebuilt image was not serving. |
| LiteLLM mock `chat-mock` on host port 14000 | FAIL | Image `ghcr.io/berriai/litellm:main-latest`. The process was up and was not listening on port 4000. Host calls were reset. A mock response would not have been inference. |
| Main-project mock overlay | FAIL | `retailpartnerx-kp-litellm-db-1` healthcheck timed out (`/var/run/postgresql:5432 - no response`). Its volume was not deleted. |
| Live model tool-calling, Ollama, vLLM, paid cloud routes | BLOCKED | Not started. Blocked by the resource constraint for this run. |
| GET latency sample | not measured | The script samples 20 GETs only after a succeeded run. That run did not happen. |
| Ruff | PASS | `.\.venv\Scripts\python.exe -m ruff check .` from `app/backend`. All checks passed. |
| Full backend pytest, Postgres DSN unset | PASS, with skips | 217 passed, 14 skipped, 134.55s. The 8 Postgres tests skip unless `TEST_POSTGRES_DSN` is set. They had already passed in the row above. |
| Deterministic GraphRAG eval | PASS, mock | `python -m evals.run_eval --report tmp/phase6-eval.json`. 12 cases, `acl_leaks` 0, retrieval recall 1.0, `failures` empty. Model URI `mock://mock-graph-rag`. The report was not committed. |

## Commands that were run

From `app/backend`:

```powershell
$env:OTEL_SDK_DISABLED='true'
$env:TEST_POSTGRES_DSN='postgresql://kp:kp@localhost:54329/knowledge'
.\.venv\Scripts\python.exe -m pytest -q tests/test_agent_runs_postgres.py --tb=short
```

From `app/infra`:

```powershell
docker compose -f docker-compose.phase6.yml up -d postgres
powershell -File scripts/phase6-docker-smoke.ps1
docker compose -f docker-compose.phase6.yml build api
```

`phase6-docker-smoke.ps1` refuses a service list that contains `ollama` or `vllm`. Stop without deleting the test volume:

```powershell
docker compose -f docker-compose.phase6.yml stop
```

Do not run `docker compose down -v` against the main project. Deleting `coraium_phase6_pg` is a separate, destructive command and was not run.

## Limits

In-process ADK sessions cannot resume a model turn. There is no native ADK cancel. There is no network sandbox and no Temporal. The ingestion queue is unchanged. A unique ledger row is not exactly-once for an effect outside this database.
