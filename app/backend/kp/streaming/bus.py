"""In-process bus and an optional single-node Kafka bus.

The Kafka client is imported only when a bootstrap server is configured.
Delivery is at-least-once. This is not an exactly-once transaction.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any


class InMemoryBus:
    """One partition in this process. poll holds records until commit or redeliver."""

    def __init__(self) -> None:
        self._queue: list[dict[str, Any]] = []
        self._inflight: list[dict[str, Any]] = []
        self.published = 0

    def publish(self, records: list[dict[str, Any]]) -> None:
        self._queue.extend(records)
        self.published += len(records)

    def poll(self, limit: int) -> list[dict[str, Any]]:
        batch = self._queue[:limit]
        self._queue = self._queue[limit:]
        self._inflight = list(batch)
        return batch

    def commit(self) -> None:
        self._inflight = []

    def redeliver(self) -> None:
        self._queue = list(self._inflight) + self._queue
        self._inflight = []

    def requeue(self, records: list[dict[str, Any]]) -> None:
        self._queue = list(records) + self._queue
        self._inflight = []


class KafkaBus:
    """Single topic on one broker. Offsets commit only after a successful batch.

    The consumer stays on one event loop so commit and seek use the same
    assignment. A crash before commit leaves the group at the previous offset.
    This is still one broker and at-least-once, not exactly-once and not HA.
    """

    def __init__(self, bootstrap: str, topic: str = "kp.knowledge"):
        if not bootstrap:
            raise ValueError("kafka bootstrap is empty")
        self.bootstrap = bootstrap
        self.topic = topic
        self._group = "kp-streaming-projection"
        self._loop = asyncio.new_event_loop()
        self._consumer = None
        self._rewind: list[tuple[Any, int]] = []
        self.commits = 0

    def publish(self, records: list[dict[str, Any]]) -> None:
        self._loop.run_until_complete(_kafka_publish(self.bootstrap, self.topic, records))

    def poll(self, limit: int) -> list[dict[str, Any]]:
        return self._loop.run_until_complete(self._poll(limit))

    def commit(self) -> None:
        self._loop.run_until_complete(self._commit())

    def redeliver(self) -> None:
        """Seek this consumer back to the uncommitted batch. A new process uses the group offset."""
        self._loop.run_until_complete(self._rewind_uncommitted())

    def requeue(self, records: list[dict[str, Any]]) -> None:
        del records
        self.redeliver()

    def close(self) -> None:
        try:
            if self._consumer is not None and not self._loop.is_closed():
                self._loop.run_until_complete(self._consumer.stop())
                self._consumer = None
        finally:
            if not self._loop.is_closed():
                self._loop.close()

    async def _ensure(self) -> None:
        if self._consumer is not None:
            return
        from aiokafka import AIOKafkaConsumer

        self._consumer = AIOKafkaConsumer(
            self.topic,
            bootstrap_servers=self.bootstrap,
            group_id=self._group,
            auto_offset_reset="earliest",
            enable_auto_commit=False,
        )
        await self._consumer.start()

    async def _poll(self, limit: int) -> list[dict[str, Any]]:
        await self._ensure()
        self._rewind = []
        found: list[dict[str, Any]] = []
        for _ in range(10):
            batches = await self._consumer.getmany(timeout_ms=1000, max_records=limit)
            for tp, messages in batches.items():
                if messages:
                    self._rewind.append((tp, int(messages[0].offset)))
                for message in messages:
                    found.append(json.loads(message.value.decode("utf-8")))
            if found:
                break
        return found[:limit]

    async def _commit(self) -> None:
        if self._consumer is None or not self._rewind:
            return
        await self._consumer.commit()
        self._rewind = []
        self.commits += 1

    async def _rewind_uncommitted(self) -> None:
        if self._consumer is None:
            return
        for tp, offset in self._rewind:
            self._consumer.seek(tp, offset)
        self._rewind = []


async def _kafka_publish(bootstrap: str, topic: str, records: list[dict[str, Any]]) -> None:
    from aiokafka import AIOKafkaProducer

    producer = AIOKafkaProducer(bootstrap_servers=bootstrap)
    await producer.start()
    try:
        for record in records:
            await producer.send_and_wait(topic, json.dumps(record).encode("utf-8"))
    finally:
        await producer.stop()


