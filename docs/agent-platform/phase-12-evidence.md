# Phase 12 verification — 2026-12-01

Branch `feat/phase12-enterprise-evidence`, stacked on Phase 11. Decision: [ADR-020](../../architecture/adr/ADR-020-single-node-kraft.md). Runbook: [streaming-runbook.md](./streaming-runbook.md).

Windows 10.0.26200 reported by the agent environment. `platform.uname` during the smoke reported Windows 11, AMD64, Intel64 Family 6 Model 142 Stepping 10, GenuineIntel. Backend tests used `app/backend/.venv` (Python 3.14.6). No cloud API key.

## Compose and Helm

| Command | Result |
| --- | --- |
| `docker info` | **BLOCKED**. Client 29.9.2 responded. The server line was `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine`. Profiles were not started. |
| `docker compose -f app/infra/docker-compose.yml --profile obs --profile gateway --profile flags --profile llm --profile interop --profile streaming config --quiet` | Exit 0. The file parsed. Compose warned that `INTEROP_SIGNING_KEY` is blank. This does not start containers. |
| `helm version` | v4.3.0 |
| `helm template kp app/infra/helm/knowledge-platform -f app/infra/helm/knowledge-platform/values-desktop.yaml` | Exit 0. The render includes NetworkPolicy objects. A search of the render found no Kafka or Strimzi resource. The chart was not installed. Enforcement was not tested. |

Docker Desktop's CNI still does not prove NetworkPolicy. [k8s-hardening.md](../infra/k8s/k8s-hardening.md) keeps the "not run yet" row. Helm values were not changed. Diagrams were not rebuilt.

External providers stay opt-in. The blank interop signing key is the compose default when the variable is unset. Remote interop was not enabled.

## Broker decision

Single-node KRaft stays. Image `apache/kafka:3.9.1`, heap `-Xmx512M -Xms512M`, volume `streaming_kafka`, host listener `127.0.0.1:9094` PLAINTEXT. Strimzi is not installed. See ADR-020.

## Backup and restore

**BLOCKED.** The daemon was down, so dump and restore were not run. RPO and RTO are not measured. The command that was not run is in the runbook. In-process only: a read before `drain` was empty (`stopped_consumer_unread` true) and the read after `drain` recovered in **0.021 ms**. That is not a Postgres or broker restart.

## Streaming smoke

`scripts/load_smoke.py --scenario streaming --count 50 --label streaming-memory`

| Field | Value |
| --- | --- |
| Samples / concurrency | 50 / 1 |
| Errors | 0 |
| Throughput | 19931 /s |
| Lag p50 / p95 / p99 | 0.039 / 0.084 / 0.144 ms |
| Recovery after a stopped consumer | 0.021 ms |
| Model | MOCK path. No local model and no broker |
| Raw | [smoke_streaming-memory_50x1.json](../load-testing/load/smoke_streaming-memory_50x1.json) |

This loop is not the chat baseline in [load-report.md](../quality/load-report.md) §1.

## Negative checks

`tests/test_phase12_ops.py`: **4 passed** (0.64s).

| Check | Result |
| --- | --- |
| Delegation token with `tenant` `synthetic-tenant` | Denied, reason `unsupported_tenant`. This is not multi-tenant isolation. |
| Span outcome `sk-live-marker` | `RedactionError` |
| `uv lock --check` from `app/backend` | Exit 0 |
| `debezium`, `apicurio`, `flink`, `strimzi` in `pyproject.toml` and `uv.lock` | Absent. `aiokafka` is in the lockfile |

## Not claimed

Exactly-once, HA, NetworkPolicy enforcement, multi-tenant isolation, a measured RPO or RTO, and a production-ready broker.
