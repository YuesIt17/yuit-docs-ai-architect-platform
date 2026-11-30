# Operational visibility (Phase 7)

Agent-specific signals on top of the existing OTel → Prometheus/Grafana/Loki/Tempo stack ([ADR-006](../../architecture/adr/ADR-006-observability.md)). This document defines SLIs. It does **not** claim SLO achievement without a measured load baseline.

## Distinctions

| Path | What it is |
| --- | --- |
| Synchronous invoke | `/v1/chat` and `/v1/agents/{id}/invoke` — in-request spans under the HTTP parent |
| Durable ledger run | `/v1/agent-runs` — accepted after admission; worker spans are **new roots** correlated by `run_id` |
| Rejected admission | Never becomes an accepted run (403/policy); counted on `agent_unauthorized_blocks_total{boundary="admission"}` |
| Cancellation | Terminal `cancelled` (e.g. expired approval) — **not** a failure |
| Failure | Terminal `failed` with bounded `error_code` |

In-process Prometheus counters reset on process restart. Prefer scrape-based rates over absolute counters when diagnosing across restarts.

## SLI definitions

| SLI | Numerator | Denominator | Window | Exclusions | Source |
| --- | --- | --- | --- | --- | --- |
| Accepted-run terminal completion | `agent_run_terminal_total{status="succeeded"}` | terminals with `status=~"succeeded\|failed"` | 1h–24h | `cancelled`; rejected admission | Prometheus |
| Time-to-result | histogram `agent_run_time_to_result_ms` | same series | 5m rate → quantile | cancelled-only samples N/A | Prometheus |
| Tool error / deny rate | `agent_tool_outcomes_total{outcome=~"denied\|error"}` | all `agent_tool_outcomes_total` | 5m | none | Prometheus |
| Gateway availability (worker probe) | probes with `result!="unavailable"` | all `agent_gateway_probes_total` | 5m | `not_called` when probe disabled | Prometheus |
| Unauthorized-action blocks | `agent_unauthorized_blocks_total` | n/a (count/rate) | 5m | ACL retrieval denies already on `acl_denies_total` | Prometheus |
| Recovery latency | time from lease expiry / retry event to next successful claim | operational stopwatch / Tempo | drill | speculative p99 without load | Tempo + drill notes |

**Unavailable / unmeasured without load:** formal SLO targets (% / latency budgets). Draft targets in [agent-runs.md](./agent-runs.md) remain unpromoted.

## Dashboards

| Dashboard | UID | Notes |
| --- | --- | --- |
| KP Overview | `kp-overview` | Chat/RAG/ACL/BFF |
| Agent Platform Ops | `agent-platform-ops` | Phase 7 agent/tool/run panels |

Queries are provisioned under `app/infra/grafana/provisioning/dashboards/json/`. Live Grafana rendering requires Compose profile `obs` and a scraping API; mark live UI verification separately in evidence.

## Failure classification (span attributes)

Bounded `outcome` / `error_category` on domain spans: `success`, `degraded`, `denied`, `failed`, `cancelled`, `retry` and categories such as `gateway_unavailable`, `tool_denied`, `policy_denied`, `lease_lost`. Correlate in Tempo by `request_id` or `run_id`.
