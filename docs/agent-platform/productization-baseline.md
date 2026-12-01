# Productization baseline — 2026-12-01

Parent is `origin/main` at `d3b9ce6` (merge of PR #22, which contains merged PR #21). This change did not treat PR #21 as unverified runtime proof. Earlier live notes stay in [phases-9-12-evidence.md](./phases-9-12-evidence.md).

Environment: Windows, CPython 3.14.6 in `app/backend/.venv`. `py -3.12` reported that Python 3.12 is not installed. Docker engine 29.9.2 responded to `docker version`. This session did not start Compose. `aiokafka` is still an optional extra and was not importable for the Kafka test, which remains skipped without `TEST_KAFKA_BOOTSTRAP`.

## Commands

```powershell
$env:OTEL_SDK_DISABLED='true'
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evals.run_eval --report ..\..\tmp\productization-eval-report.json
```

From the repository root:

```powershell
$env:PYTHONPATH='tools/diagrams;app/backend'
app\backend\.venv\Scripts\python.exe -m pytest -q tests/architecture
$env:PYTHONPATH='app/backend'
app\backend\.venv\Scripts\python.exe scripts\product_quickstart.py
```

Frontend: `npm run build` in `app/frontend` (tsc and Vite). BFF was not changed, so Go checks were not run. `kp/agent/graph.py` and the Helm chart were not changed, so diagrams were not rebuilt.

## Results

| Check | Result |
| --- | --- |
| ruff | All checks passed |
| pytest | 300 passed, 12 skipped, 111.57s |
| eval | Exit 0. `llm` `mock://mock-graph-rag`, embeddings MOCK, 16 cases, `failures` `[]`, `acl_leaks` 0, `retrieval_recall` 1.0. Report left in `tmp/` |
| architecture | 69 passed, 32.00s |
| quickstart | `allowed=200 denied=403 seconds=0.722`. Process exit only |
| frontend build | tsc and Vite succeeded |
| Python 3.12 | NOT_VERIFIED locally. CI on the previous streaming PR used 3.12. This branch's CI is the next check |
| aiokafka on this venv | BLOCKED as before (optional extra, not installed). Offset-commit behavior is covered by a stub, not a broker |
| Kafka, Postgres, Qdrant, Neo4j this session | NOT_VERIFIED. Not started |
| Phase 11 review from a broker | NOT_VERIFIED. `wire_kafka_review` runs only when the streaming worker has `kafka_bootstrap_servers` |
| LiteLLM, Ollama, Flagd, Grafana, Helm install, NetworkPolicy, GPU | NOT_VERIFIED. Unchanged from the phase 9–12 matrix |

Skipped tests need `TEST_POSTGRES_DSN`, `TEST_KAFKA_BOOTSTRAP`, `TEST_REDIS_URL`, or optional OCR/Celery imports. They were not converted into passes.

## Ordering gate

A live Qdrant write that fails on Neo4j does not publish the in-memory version. The bus is not committed. The next delivery applies both surfaces and only then becomes readable. Quarantine rows omit source text and keep a content hash. A deferred review does not advance the applied mark, so a later delivery can open the review. Unit tests: `tests/test_milestone0_ordering.py`.
