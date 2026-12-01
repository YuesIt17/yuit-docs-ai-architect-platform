# Product quickstart

This checks the in-process API. It does not start Docker.

From the repository root, with the backend virtualenv:

```powershell
$env:PYTHONPATH='app/backend'
$env:OTEL_SDK_DISABLED='true'
app\backend\.venv\Scripts\python.exe scripts\product_quickstart.py
```

A successful run prints `allowed=200` and `denied=403`. On 2026-12-01 that took 0.722 seconds on this Windows machine. A fresh Linux clone was not timed.

The UI route is `/products`. The demo role switcher selects the bearer. A manager can request the Northwind evidence report. An associate can request the wellness journey. A guest is denied.

Engineering spec drafting is `POST /v1/products/engineering/specs` with body `{"issue_id": "ISSUE-14"}` and the manager token. Applying a patch returns HTTP 501.

Rollback is process exit. No container is created.
