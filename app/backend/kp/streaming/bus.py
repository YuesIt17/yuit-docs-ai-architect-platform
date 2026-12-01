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
    """Single topic on one broker. A failed poll leaves the group offset uncommitted."""

    def __init__(self, bootstrap: str, topic: str = "kp.knowledge"):
        if not bootstrap:
            raise ValueError("kafka bootstrap is empty")
        self.bootstrap = bootstrap
        self.topic = topic
        self._group = "kp-streaming-projection"
        self._inflight = False

    def publish(self, records: list[dict[str, Any]]) -> None:
        asyncio.run(_kafka_publish(self.bootstrap, self.topic, records))

    def poll(self, limit: int) -> list[dict[str, Any]]:
        records = asyncio.run(_kafka_poll(self.bootstrap, self.topic, self._group, limit))
        self._inflight = bool(records)
        return records

    def commit(self) -> None:
        self._inflight = False

    def redeliver(self) -> None:
        """The next poll uses auto_offset_reset only for a new group.

        This bus does not commit inside poll, so a restarted consumer in the
        same group reads from the last committed offset. Tests that need an
        immediate redelivery use InMemoryBus.
        """
        self._inflight = False

    def requeue(self, records: list[dict[str, Any]]) -> None:
        del records
        self._inflight = False


async def _kafka_publish(bootstrap: str, topic: str, records: list[dict[str, Any]]) -> None:
    from aiokafka import AIOKafkaProducer

    producer = AIOKafkaProducer(bootstrap_servers=bootstrap)
    await producer.start()
    try:
        for record in records:
            await producer.send_and_wait(topic, json.dumps(record).encode("utf-8"))
    finally:
        await producer.stop()


async def _kafka_poll(bootstrap: str, topic: str, group: str, limit: int) -> list[dict[str, Any]]:
    from aiokafka import AIOKafkaConsumer

    consumer = AIOKafkaConsumer(
        topic,
        bootstrap_servers=bootstrap,
        group_id=group,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
    )
    await consumer.start()
    try:
        found: list[dict[str, Any]] = []
        for _ in range(10):
            batches = await consumer.getmany(timeout_ms=1000, max_records=limit)
            for messages in batches.values():
                for message in messages:
                    found.append(json.loads(message.value.decode("utf-8")))
            if found:
                break
        return found[:limit]
    finally:
        await consumer.stop()
