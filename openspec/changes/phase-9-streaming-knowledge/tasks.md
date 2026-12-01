# Tasks: Phase 9 streaming knowledge

- [x] Schema `streaming_knowledge` applied by the store, not by `init.sql`
- [x] Versioned `document.upserted` and `document.revoked` events
- [x] Bounded relay and consumer
- [x] Idempotent apply, stale-version skip, quarantine, replay, revoke fence
- [x] Compose profile `streaming` with one KRaft broker
- [x] CI Kafka service so the broker test is not skip-only in CI
- [x] ADR-017 and phase-9 evidence
- [ ] Live Qdrant, live Neo4j, and a local broker run (blocked: Docker daemon down on 2026-12-01)
