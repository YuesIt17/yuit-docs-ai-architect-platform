# Phase 9 — Event-driven AI and real-time knowledge

Status: proposed implementation brief. Follow AGENTS.md. All repository text English.

The 2026-12-01 implementation followed a different list, written down before this brief was on `main`. That list is [phase-9-derived-acceptance.md](./phase-9-derived-acceptance.md). What was actually run is in [phase-9-evidence.md](./phase-9-evidence.md). The brief below is the reviewed text from `main`. It is not a claim that every acceptance row here already passed.

## Objective and sources

Implement one real, local, replayable supplier-policy change pipeline into the existing Qdrant/Neo4j GraphRAG, inspired by Confluent, The Developer's Guide to RAG with Data Streaming (2025), pp. 6–11. The outbox, projection fencing and acceptance criteria below are Coraium design proposals, not vendor claims. Do not copy vendor diagrams or require Confluent Cloud.

## WP0 — Inspect and specify

Read roadmap, capabilities, delivery workflow, Phase 4–8 evidence, ADR-016, actual ingestion, ACL, retrieval, migrations, Compose and CI. Phase 8 evidence reports 247 passed/14 skipped and 69 architecture tests, protocol verified/model MOCK; its supplier graph is synthetic fixtures, not Neo4j. Preserve that distinction. Record current HEAD, environment, baseline ruff/pytest/eval and architecture tests. Recheck unresolved live gates when feasible; record blockers separately. Create OpenSpec-compatible proposal/design/tasks/spec and next available ADR. Branch from reviewed roadmap; no direct main commit.

## WP1 — Source and event contracts

Choose one synthetic supplier policy document and an authoritative PostgreSQL metadata/version record, reusing existing storage where possible. If source content is in MinIO, stage immutable content before committing its reference and hash; handle orphan cleanup. Commit metadata/version and outbox row atomically. Use event_id, schema_version, event_type, document_id, monotonic document_version, occurred_at, correlation_id, content_ref/hash where needed. Define upsert/delete/ACL-change semantics. No raw text, secrets, prompts or user identifiers in Kafka. Validate schemas and compatibility in CI. Reject unsupported tenant context; do not claim tenant isolation. Key by stable document ID. Record retention, tombstones, size limits and source-of-truth ownership.

## WP2 — Optional Kafka transport

Use pinned Apache Kafka KRaft single-node Compose profile, off by default; choose a maintained Python client compatible with CI Python 3.12. Document resource footprint, internal listener configuration, readiness, bounded retention and local-only exposure. No ZooKeeper, Flink, Debezium, Connect, Strimzi or cloud dependency in this phase. Implement bounded outbox relay with retry/backoff, leases or safe concurrent claims, broker acknowledgement before marking sent; crash after publish may duplicate. Use at-least-once semantics, not exactly-once. Consumer commits offsets only after durable processing outcome. Explicit poison-event quarantine with sanitized metadata and operator replay; no infinite retry or silent skip. Avoid unbounded queues. Preserve existing Celery/Redis and run ledger responsibilities.

## WP3 — Version-aware GraphRAG projection

Reuse actual ingestion, chunking, embedding and graph projection code, not a second RAG stack. Deterministic chunk IDs, content hashes and embedding model/version; reuse unchanged embeddings only when safe. Track per-document target and published versions in durable metadata. Stage versioned Qdrant and Neo4j writes, publish visibility only after both succeed and current source version still matches. Every retrieval path (vector, graph traversal, citations, caches, MCP/A2A if applicable) must enforce current authoritative ACL and active version; fail closed if unavailable. Revocation/deletion must deny immediately after authoritative commit even while consumer lags; stale replay must not resurrect content. Handle graph edges/shared entities without deleting unrelated documents. Reconcile partial writes, retries, concurrent workers, old versions and orphaned projections. Document consistency tradeoffs and physical deletion/retention separately. Never silently return obsolete evidence as fresh. If current retrieval cannot enforce the fence, stop and document the gap before enabling streaming.

## WP4 — Operations and rollback

Expose bounded metrics: outbox age/backlog, consumer lag, processing failures, projection freshness, retries, quarantine, reconciliation. Use OTel correlation with allowlisted attributes, no sensitive payloads or high-cardinality metric labels. Add Grafana config and runbook. Measure source commit to successful authorized retrieval (p50/p95, sample count, hardware, workload, embedding mode), and recovery after interruption. Compare existing ingestion under equivalent workload; distinguish real broker/store from MOCK embeddings. No speculative throughput/SLO claims. Define mode switching: stop intake/relay as appropriate, drain or reconcile outstanding versions, preserve revocation fences, prevent competing writers; default non-Kafka mode remains functional. Never drop pending events to roll back.

## WP5 — Acceptance tests

- AC01: baseline and final ruff, pytest, architecture tests, eval gate; lockfile synced, CI Python 3.12 verified or explicitly blocked.
- AC02: actual local Kafka producer/consumer handshake and event contract validation; profile off preserves baseline.
- AC03: transaction rollback emits no committed outbox event; broker outage preserves pending work; relay crash after publish recovers.
- AC04: duplicate delivery and consumer crash before offset commit do not duplicate logical chunks/edges or visible versions.
- AC05: out-of-order old event and concurrent processing cannot overwrite latest version.
- AC06: synthetic supplier policy v1→v2 appears through actual Qdrant and Neo4j GraphRAG with new citation/provenance; old evidence not returned as current.
- AC07: inject failure between vector and graph writes; no mixed-version evidence; retry/reconciliation restores consistent visibility.
- AC08: delete and ACL revoke deny immediately while broker/consumer stopped; replay cannot resurrect; authorized control query succeeds.
- AC09: malformed schema, unsupported tenant, unauthorized producer/access, poison event and secret canaries tested; demo network limitations explicit.
- AC10: broker/consumer restart and bounded replay recover; quarantine/replay and rollback demonstrated.
- AC11: measured freshness, lag and recovery report with actual sample counts and environment; dashboard config vs live render distinguished.
- AC12: deterministic eval case for stale/revoked evidence fails deliberate regression then passes after restore; no raw traces in public dataset.
- AC13: docs, ADR, capability map, README, roadmap, presentation and runbook agree with evidence; rebuild generated diagrams if required by AGENTS.md.

## Deliverables

Implementation, migrations, versioned schema, tests, optional Compose profile, runbook, ADR, OpenSpec notes, docs/agent-platform/phase-9-evidence.md with commands and per-AC PASS/FAIL/BLOCKED/NOT_VERIFIED, measured results and security limitations. Keep temporary reports in tmp/. Do not claim real Kafka integration from mocks, production HA from single broker, full tenant isolation, or live LLM inference from MOCK. Do not implement Phases 10–12. Stop at a reviewable PR; no automatic merge.
