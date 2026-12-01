# Productization evidence — phases 13–16

Date: 2026-12-01. Branch intent: `feat/productization-phases-13-16` from `d3b9ce6`. PR #21 is merged. This document does not call that merge a new live-runtime proof.

## Acceptance

| ID | Status |
| --- | --- |
| E13-01 … E13-05 | PASS in process / MOCK. Live broker freshness NOT_VERIFIED |
| E14-01 … E14-03, E14-05 | PASS in process |
| E14-04 | NOT_IMPLEMENTED. Manual patch text after approval |
| E15-01 … E15-05 | PASS in process. Public pages not re-fetched |
| E16-01 | Inventory recorded. License DEFERRED |
| E16-02 | PASS on this Windows tree. Fresh Linux clone NOT_VERIFIED |
| E16-03 … E16-04 | PASS in process |
| E16-05 | Docs drafted. No release |

Details: [phase-13](./phase-13-evidence.md), [phase-14](./phase-14-evidence.md), [phase-15](./phase-15-evidence.md), [phase-16](./phase-16-evidence.md), [baseline](./productization-baseline.md).

## Capability matrix

| Capability | Status |
| --- | --- |
| Projection commit after both live surfaces | IMPLEMENTED, unit-tested. Live Qdrant/Neo4j not re-run |
| Kafka offset commit on the long-lived consumer | IMPLEMENTED, stub-tested. Broker NOT_VERIFIED this session |
| Phase 11 trigger on the Kafka worker | CONFIGURED in `kp.streaming.worker` when bootstrap is set. RUNTIME_VERIFIED: no |
| Enterprise evidence report | MOCK_TESTED / in-process |
| Engineering spec, AutoReview, approval | MOCK_TESTED. Patch execution NOT_IMPLEMENTED |
| Nutrition, fitness, health evidence | MOCK_TESTED. Non-clinical |
| Python client `sdk/python/coraium` | IMPLEMENTED, contract-tested, not published |
| Open-source license | DEFERRED pending owner decision |
| LiteLLM, Ollama, Flagd, Grafana, Helm NetworkPolicy, GPU, multi-broker HA | NOT_VERIFIED |

## Rollback

Product manifests can be disabled with `spec.enabled: false`. `STREAMING_KNOWLEDGE` still defaults off. The new run actions do not replace `record_demo_policy_acknowledgement`. Dropping this branch removes the product routes.

## Release recommendation

Do not tag. The candidate is reviewable in-process code. It is not v1.0 and not production-ready. A tag waits on a license decision, a Python 3.12 CI pass for this branch, and the still-open live gates.
