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
