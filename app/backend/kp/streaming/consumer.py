"""Bounded consumer. A poison event is quarantined and the partition continues.

A crash after stage and before commit does not authorize the document.
Redelivery of the same event applies once.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from kp.streaming.bounds import BoundExceeded, Bounds, ConcurrencyGate
from kp.streaming.events import REVOKED, SUPPLIER_CHANGED, IncompatibleEvent, ReviewDeferred, validate_event
from kp.streaming.projection import SingleDocWriter
from kp.streaming.redact import redact_event_payload


class Consumer:
    def __init__(self, store, projection, bounds: Bounds, *, clock: Callable[[], float] | None = None):
        self.store = store
        self.projection = projection
        self.bounds = bounds
        self.clock = clock or time.monotonic
        self.crash_before_commit = False
        self.live_writer: SingleDocWriter | None = None
        self.live_targets = None
        self._gate = ConcurrencyGate(bounds.max_concurrency)
        self._supplier = None
        self._review = None
        self.deferred_reviews: list[str] = []

    def set_supplier_handler(self, handler) -> None:
        self._supplier = handler

    def set_review_callback(self, callback) -> None:
        """Optional read-only review. It runs only after a projection commit."""
        self._review = callback

    def consume_available(self, bus) -> list[str]:
        start = self.clock()
        outcomes: list[str] = []
        batches = 0
        while batches < self.bounds.max_batches:
            if self.clock() - start >= self.bounds.time_budget_s:
                break
            records = bus.poll(self.bounds.batch_size)
            if not records:
                break
            if not self._gate.acquire_nowait():
                bus.requeue(records)
                raise BoundExceeded("consumer concurrency")
            crashed = False
            try:
                for record in records:
                    outcome = self.handle_one(record)
                    outcomes.append(outcome)
                    if outcome == "crashed":
                        crashed = True
                        break
            finally:
                self._gate.release()
            if crashed:
                bus.redeliver()
                break
            bus.commit()
            batches += 1
        return outcomes

    def handle_one(self, raw) -> str:
        try:
            event = validate_event(raw)
        except IncompatibleEvent as exc:
            self.store.quarantine(redact_event_payload(raw), str(exc))
            self.store.advance_offset("projection", "outbox")
            return "quarantine"
        event_id = event["event_id"]
        if self.store.already_applied(event_id):
            if self._review_blocked(event):
                return "crashed"
            self.store.advance_offset("projection", "outbox")
            return "duplicate"
        current = self.projection.committed_version(event["doc_id"])
        if current is not None and int(event["version"]) <= current:
            if self._review_blocked(event):
                return "crashed"
            self.store.mark_applied(event_id, int(event["version"]))
            self.store.advance_offset("projection", "outbox")
            return "stale"
        self.projection.stage(event)
        if self.crash_before_commit:
            self.crash_before_commit = False
            return "crashed"
        # Both live surfaces must succeed before the version becomes readable.
        if self.live_writer is not None and self.live_targets is not None:
            qdrant, neo4j = self.live_targets
            try:
                self.live_writer.apply(event, qdrant, neo4j)
            except Exception:
                return "crashed"
        self.projection.commit_pending()
        if event["event_type"] == SUPPLIER_CHANGED and self._supplier is not None:
            self._supplier(event)
        if event["event_type"] == REVOKED and self._supplier is not None:
            self._supplier(event)
        if self._review_blocked(event):
            return "crashed"
        self.store.mark_applied(event_id, int(event["version"]))
        self.store.advance_offset("projection", "outbox")
        return "applied"

    def _review_blocked(self, event: dict) -> bool:
        if self._review is None or event.get("event_type") != SUPPLIER_CHANGED:
            return False
        try:
            self._review(event)
        except ReviewDeferred:
            self.deferred_reviews.append(str(event.get("event_id") or ""))
            return True
        return False
