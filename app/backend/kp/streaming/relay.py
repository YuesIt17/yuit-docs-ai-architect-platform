"""Bounded relay. Unpublished outbox rows move to the bus in capped batches."""

from __future__ import annotations

import time
from collections.abc import Callable

from kp.streaming.bounds import BoundExceeded, Bounds, ConcurrencyGate


class Relay:
    def __init__(self, store, bus, bounds: Bounds, *, clock: Callable[[], float] | None = None):
        self.store = store
        self.bus = bus
        self.bounds = bounds
        self.clock = clock or time.monotonic
        self._gate = ConcurrencyGate(bounds.max_concurrency)

    def run_once(self) -> int:
        start = self.clock()
        published = 0
        batches = 0
        while batches < self.bounds.max_batches:
            if self.clock() - start >= self.bounds.time_budget_s:
                break
            if not self._gate.acquire_nowait():
                raise BoundExceeded("relay concurrency")
            try:
                rows = self.store.claim_unpublished(self.bounds.batch_size)
                if not rows:
                    break
                self.bus.publish(rows)
                self.store.mark_published([row["event_id"] for row in rows])
                published += len(rows)
                batches += 1
            finally:
                self._gate.release()
        return published
