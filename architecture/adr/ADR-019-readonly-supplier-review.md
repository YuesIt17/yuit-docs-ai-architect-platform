# ADR-019: Read-only supplier-policy review on the run ledger

## Status

Accepted

## Context

A published `supplier_policy.changed` event can ask for a review. The existing ledger action, `record_demo_policy_acknowledgement`, is a simulated human approval. It inserts one row in `agent_run_side_effects` and requires a different compliance officer. A policy-change review must not acknowledge anything, must not impersonate that officer, and must not trust a role carried on the event.

## Decision

Add one read-only action, `supplier_policy_change_review`, for `supplier-policy-evidence-reviewer`.

- The caller is the existing service principal `svc-adk-reviewer` with role `category_manager`. That role is the manifest's required role. The event's role field is ignored.
- `RunService.create` still rejects this action unless the trigger passes the service principal. HTTP create stays on the acknowledgement action only.
- The worker may move this action from `running` to `succeeded` without waiting for approval. It does not insert `agent_run_side_effects`. The acknowledgement check constraint is unchanged.
- The trigger identity `(event_id, rule_version, agent_id, document_version)` is inserted in the same transaction as the run. A redelivery returns that row.
- The review starts only after the Phase 9 watermark matches the published version. Stale, revoked, and unreadable versions do not start. Kill switch and `can_access` run again at execution.
- Caps are concurrency, the existing attempt and deadline settings, a token-budget field, and causal depth 1. The review does not publish another knowledge event.
- The model path is MOCK. No live model call is added.

## Consequences

- `record_demo_policy_acknowledgement` still needs a different compliance officer, a digest, and an expiry. Its tests stay on that path.
- A live Kafka trigger is not built. The broker was not verified in this run. See [phase-11-evidence.md](../../docs/agent-platform/phase-11-evidence.md).
- The new transition `running -> succeeded` is only used by this read-only action.
