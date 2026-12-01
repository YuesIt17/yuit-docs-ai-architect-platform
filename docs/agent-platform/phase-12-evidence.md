# Phase 12 verification — 2026-12-01

Branch `feat/phase12-enterprise-evidence`, stacked on Phase 11. Decision: [ADR-020](../../architecture/adr/ADR-020-single-node-kraft.md). Runbook: [streaming-runbook.md](./streaming-runbook.md).

Windows 10.0.26200 reported by the agent environment. `platform.uname` during the smoke reported Windows 11, AMD64, Intel64 Family 6 Model 142 Stepping 10, GenuineIntel. Backend tests used `app/backend/.venv` (Python 3.14.6). No cloud API key.

## Compose and Helm

| Command | Result |
| --- | --- |
| `docker info` | First run **BLOCKED** (engine pipe missing). Later recheck: server version 29.9.2. Only the `streaming` profile was started. `obs`, `gateway`, `flags`, `llm`, and `interop` were left stopped on purpose. |
| `docker compose -f app/infra/docker-compose.yml --profile obs --profile gateway --profile flags --profile llm --profile interop --profile streaming config --quiet` | Exit 0. The file parsed. Compose warned that `INTEROP_SIGNING_KEY` is blank. This does not start containers. |
| `helm version` | v4.3.0 |
| `helm template kp app/infra/helm/knowledge-platform -f app/infra/helm/knowledge-platform/values-desktop.yaml` | Exit 0. The render includes NetworkPolicy objects. A search of the render found no Kafka or Strimzi resource. The chart was not installed. Enforcement was not tested. |

Docker Desktop's CNI still does not prove NetworkPolicy. [k8s-hardening.md](../infra/k8s/k8s-hardening.md) keeps the "not run yet" row. Helm values were not changed. Diagrams were not rebuilt.

External providers stay opt-in. The blank interop signing key is the compose default when the variable is unset. Remote interop was not enabled.

## Broker decision

Single-node KRaft stays. Image `apache/kafka:3.9.1`, heap `-Xmx512M -Xms512M`, volume `streaming_kafka`, host listener `127.0.0.1:9094` PLAINTEXT. Strimzi is not installed. See ADR-020.

The first start exited 1: `appuser` could not format the root-owned volume (`AccessDeniedException` on `/tmp/kafka-logs`). The image's BusyBox `setpriv` and `su` cannot drop back to uid 1000, so the laptop service sets `user: "0:0"`. That is a local permission workaround, not a hardened deployment. After that change the broker logged `Kafka Server started`.

## Backup and restore

Recheck on the idle Compose database `knowledge` (`postgres:16-alpine`, host port 54328). `pg_dump` of schemas `streaming_knowledge` and `agent_platform`, then `DROP SCHEMA ... CASCADE`, then `psql -f` of that dump.

| Step | Observed |
| --- | --- |
| Dump | 1482.8 ms |
| Drop | 1027.5 ms |
| Restore | 1648.1 ms |
| Heads / outbox / triggers / runs before and after | 1 / 1 / 0 / 6 |

The database was idle, so this is not a measured recovery-point window. The restore time is this one idle run on this machine, not an RTO guarantee. The in-process smoke recovery of 0.021 ms is still a memory drain, not this Postgres restore.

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
