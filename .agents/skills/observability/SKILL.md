---
name: observability
description: >-
  Uses the existing OpenTelemetry, Prometheus, and BFF metrics in Coraium for
  diagnosis. Use when adding a span or reading a runbook. Do not claim a Grafana
  panel was seen unless an evidence file records it.
paths:
  - "app/backend/kp/observability/**/*.py"
  - "app/bff/internal/obs/**/*.go"
---

# Observability

Python spans: `app/backend/kp/observability/spans.py`. Tracing setup: `tracing.py`. Metrics endpoint is `/metrics` on the API when enabled (`kp/main.py`).

BFF: `app/bff/internal/obs/obs.go`. Admin `/metrics` is on the admin listener in `server.go`, not the public ingress.

Runbooks: `docs/agent-platform/ops-runbook.md`, `docs/agent-platform/operational-visibility.md`. Phase 7 evidence separates unit span tests from live Grafana rendering.

## Stop

Do not put prompt text, document bodies, or tokens on span attributes. Do not raise a cardinality bomb with raw user ids as metric labels if the existing allowlist does not include them.
