# Proposal: Phase 10 one enrichment slice

## Problem

The streaming path can project a document, but it does not yet keep one stateful fact: which policy version a supplier is on.

## User

Platform maintainers comparing a Python consumer with Debezium, a schema registry, and Flink on a single synthetic join.

## Boundaries

- One outbox event, `supplier_policy.changed`, for the logical change.
- The consumer writes one Postgres (or memory) row: supplier id, policy `doc_id`, policy version.
- Fixture text is the existing `sup-pol-002` excerpt.
- The Phase 9 version and ACL fence stays. No new cache.

## Non-goals

Debezium, Kafka Connect, Apicurio, Flink, a second publisher, and a production stream processor.

## Acceptance

The enrichment test, negative tests for a stale version, a duplicate, and a revoked policy, a replay of the join, and a written deferral with a measured Python lag.
