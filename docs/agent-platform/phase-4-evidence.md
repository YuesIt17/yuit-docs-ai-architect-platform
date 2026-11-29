# Phase 4 verification — 2026-11-29

Recorded before the Google ADK reviewer was added. The backend tree at `origin/main` (`2cc6da3`) matched the tree that was executed (`0c3f720`) for `app/backend`. These results do not by themselves show that the Compose path ran.

Environment: Windows, Python 3.14.6 (`app/backend/.venv`), `OTEL_SDK_DISABLED=true`. No cloud API keys were set. Docker Desktop's engine pipe was not available.

| Scenario | Result | Evidence |
| --- | --- | --- |
| Ruff | PASS | `.\.venv\Scripts\python.exe -m ruff check .` from `app/backend`. All checks passed. |
| Registry, flags, gateway, ACL, auth, eval unit tests | PASS, mock | `pytest -q` on `tests/test_agent_registry.py`, `tests/test_feature_flags.py`, `tests/test_llm_gateway.py`, `tests/test_acl.py`, `tests/test_sec_auth_llm.py`, `tests/test_evals.py`. 69 passed. |
| Full backend unit tests | PASS, mock | `pytest -q`. 184 passed, 6 skipped. Skips are optional Celery, optional RapidOCR, and two cache cases that did not hit. |
| Deterministic GraphRAG eval | PASS, mock | `python -m evals.run_eval --report tmp-eval-report.json`. 12 cases, `acl_leaks` 0, retrieval recall 1.0, `failures` empty. Model URI `mock://mock-graph-rag`. The report file was not committed. |
| LiteLLM + Ollama + Flagd Compose smoke | BLOCKED | `docker version` failed: `npipe:////./pipe/dockerDesktopLinuxEngine` was not found. The planned command was `docker compose --profile gateway --profile llm --profile flags up -d litellm-db litellm ollama flagd` from `app/infra`. Normal request, gateway outage, Flagd timeout, unapproved alias, and concurrent aliases were not sent to live services. |
| Provider egress / cloud aliases | BLOCKED | Groq, Gemini, Cloudflare Workers AI, and OpenRouter were not configured and were not called. |
| Admission defects | None found | Unauthorized tool, model, runtime, and role paths already return explicit errors in the unit tests above. Flagd timeout fails closed in `tests/test_feature_flags.py`. Marked gateway mocks are not returned as cited answers in that file. |

No blocking authorization, gateway, or runtime-isolation defect was found in the mock suite. Live Compose remains not verified. Phase 5 proceeded on that basis.

## Later Compose check — 2026-11-29 evening

Docker Desktop 4.98.0 (engine 29.9.2) was running. This section does not replace the BLOCKED record above. Profiles `llm` and `vllm` were not selected. `docker compose config --services` for the mock overlay and for `docker-compose.phase6.yml` listed neither `ollama` nor `vllm`. No model image was pulled for this check.

| Check | Result | What happened |
| --- | --- | --- |
| Mock overlay `docker compose -f docker-compose.yml -f docker-compose.phase6-mock.yml --profile gateway --profile flags up -d litellm-db litellm flagd` | FAIL | `retailpartnerx-kp-litellm-db-1` stayed unhealthy: healthcheck timed out on `/var/run/postgresql:5432`. A later `up --wait` did not return within about three minutes. The existing project volume was not deleted. |
| Flagd `ghcr.io/open-feature/flagd:v0.11.1` on host port 18016 | PASS for bulk OFREP only | `POST /ofrep/v1/evaluate/flags` returned `kill_switch_agents=false`. `POST /ofrep/v1/evaluate/kill_switch_agents` returned 404. The single-flag path did not return a value. |
| LiteLLM `ghcr.io/berriai/litellm:main-latest` on host port 14000 | FAIL | The process was running and was not listening on port 4000. Host requests were reset. This is not inference and not an egress proof. |
| Phase 6 API image | Built | `coraium-phase6-api:local` `sha256:51bc4f46a3b5b11041764e0a618eb232e0812cd823ab043e336eafa833b044d5`, from `app/backend/Dockerfile`. Recreating the API container did not finish: Docker could not stop the LiteLLM container (`tried to kill container, but did not receive an exit event`). |

Live Ollama, vLLM, and model-driven tool calling were not started. They stay **NOT RUN / BLOCKED BY USER RESOURCE CONSTRAINT**.
