# Proposal: Phase 11 read-only review

## Problem

A supplier-policy change should open one review run without turning that run into an acknowledgement.

## Boundaries

The trigger uses the service principal, the existing admission path, and a unique `(event_id, rule_version, agent_id, document_version)` row. It does not trust event roles and does not publish another trigger event.

## Non-goals

A live Kafka consumer for this trigger, a human impersonation, and any change to `record_demo_policy_acknowledgement`.
