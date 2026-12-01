# Design: Phase 10 supplier-policy join

The same `publish_document(..., supplier_id=)` call writes one `supplier_policy.changed` event in the transaction that updates the head. The consumer handler `project_supplier` inserts or updates `supplier_policy_links`.

An older `policy_version` does not replace the row. The same `event_id` does not write again. `document.revoked` marks the link `revoked` when the revoke version is at least the stored version.

Replay folds the outbox into a fresh memory store and stops at the recorded head. It does not publish a second event.

Debezium, Apicurio, and Flink are not on the classpath. See ADR-018.
