"""One Kafka round trip. CI sets TEST_KAFKA_BOOTSTRAP so this is not skip-only there."""

from __future__ import annotations

import os

import pytest

from kp.streaming.bus import KafkaBus
from kp.streaming.events import build_upserted

pytest.importorskip("aiokafka")
pytestmark = pytest.mark.skipif(not os.environ.get("TEST_KAFKA_BOOTSTRAP"), reason="needs TEST_KAFKA_BOOTSTRAP")


def test_kafka_publish_and_poll_round_trip():
    event = build_upserted(
        doc_id="pol-stream-kafka",
        version=1,
        classification="internal",
        allowed_roles=["category_manager"],
        text="Shelf labels name the allergen.",
        title="Shelf label policy",
        corpus="policy",
    )
    bus = KafkaBus(os.environ["TEST_KAFKA_BOOTSTRAP"], topic=f"kp.knowledge.{event['event_id'][:8]}")
    bus.publish([event])
    polled = bus.poll(1)
    assert polled
    assert polled[0]["event_id"] == event["event_id"]
    assert polled[0]["schema_version"] == 1
