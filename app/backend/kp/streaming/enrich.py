"""One supplier-policy join on the existing consumer. No second publisher."""

from __future__ import annotations

from kp.streaming.events import REVOKED, SUPPLIER_CHANGED, IncompatibleEvent, validate_event


def project_supplier(store, event: dict) -> None:
    """Write or revoke the join row. The event is the one already in the outbox."""
    if event.get("event_type") == SUPPLIER_CHANGED:
        store.put_supplier_link(
            str(event["supplier_id"]),
            str(event["doc_id"]),
            int(event["policy_version"]),
            str(event["event_id"]),
            "published",
        )
        return
    if event.get("event_type") == REVOKED:
        store.revoke_links_for_document(str(event["doc_id"]), int(event["version"]))


def replay_supplier_links(store):
    """Fold outbox events into a fresh memory store, up to each recorded head."""
    from kp.streaming.store import MemoryStreamingStore

    rebuilt = MemoryStreamingStore()
    for raw in store.outbox_in_order():
        try:
            event = validate_event(raw)
        except IncompatibleEvent:
            continue
        head = store.get_head(event["doc_id"])
        if head is None or int(event["version"]) > int(head.version):
            continue
        project_supplier(rebuilt, event)
    return rebuilt
