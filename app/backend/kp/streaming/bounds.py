"""Hard limits for the relay and the consumer. A run stops at the first cap."""

from __future__ import annotations

import threading
from dataclasses import dataclass


class BoundExceeded(RuntimeError):
    """A second overlapping publish or consume would pass the concurrency cap."""


@dataclass(frozen=True)
class Bounds:
    batch_size: int = 32
    max_batches: int = 8
    time_budget_s: float = 2.0
    max_concurrency: int = 1

    def __post_init__(self) -> None:
        if self.batch_size < 1 or self.max_batches < 1 or self.max_concurrency < 1:
            raise ValueError("streaming bounds must be at least 1")
        if self.time_budget_s < 0:
            raise ValueError("streaming time budget must be >= 0")


class ConcurrencyGate:
    """Counts in-flight batches. acquire_nowait fails closed at the cap."""

    def __init__(self, limit: int):
        if limit < 1:
            raise ValueError("concurrency")
        self._limit = limit
        self._held = 0
        self._lock = threading.Lock()

    def acquire_nowait(self) -> bool:
        with self._lock:
            if self._held >= self._limit:
                return False
            self._held += 1
            return True

    def release(self) -> None:
        with self._lock:
            if self._held <= 0:
                raise RuntimeError("concurrency gate released too often")
            self._held -= 1
