# Tasks: Phase 10

- [x] `supplier_policy.changed` is the only outbox row for the change
- [x] Consumer writes one join row
- [x] Stale version, duplicate event, and revoke
- [x] Replay rebuilds the join up to the head
- [x] ADR-018 deferral
- [ ] Live Kafka and live Postgres for this join (still blocked: Docker down; local `aiokafka` extra did not build)
