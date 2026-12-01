"""Milestone 0: projection repair, quarantine redaction, Kafka offset commit, review wiring."""

from __future__ import annotations

from types import SimpleNamespace
from typing import NamedTuple

from kp.domain.nodes import DocumentNode
from kp.streaming.bounds import Bounds
from kp.streaming.bus import KafkaBus
from kp.streaming.events import ReviewDeferred, build_upserted
from kp.streaming.pipeline import KnowledgeStream
from kp.streaming.projection import SingleDocWriter
from kp.streaming.trigger import wire_kafka_review

MANAGER_ROLE = "category_manager"


class _TopicPartition(NamedTuple):
    topic: str
    partition: int


class _Vectors:
    def __init__(self) -> None:
        self.points: dict[str, list] = {}

    def delete_by_doc_id(self, doc_id: str) -> None:
        self.points.pop(doc_id, None)

    def upsert_chunk(self, chunk, doc) -> None:
        self.points.setdefault(doc.doc_id, []).append(chunk)


class _Graph:
    def __init__(self) -> None:
        self.docs: dict[str, object] = {}
        self.failures = 1

    def delete_document(self, doc_id: str) -> None:
        self.docs.pop(doc_id, None)

    def upsert_document(self, doc) -> None:
        if self.failures:
            self.failures -= 1
            raise RuntimeError("neo4j unavailable")
        self.docs[doc.doc_id] = doc


def _stream() -> KnowledgeStream:
    return KnowledgeStream(bounds=Bounds(batch_size=4, max_batches=2, time_budget_s=5, max_concurrency=1))


def test_failed_second_surface_is_not_published_and_replay_repairs():
    stream = _stream()
    vectors = _Vectors()
    graph = _Graph()
    stream.consumer.live_writer = SingleDocWriter()
    stream.consumer.live_targets = (vectors, graph)
    stream.publish_document(
        DocumentNode(
            doc_id="pol-repair",
            title="Repair",
            corpus="policy",
            classification="internal",
            allowed_roles=["category_manager"],
            text="current allergen text",
        )
    )
    from kp.security.rbac import Principal

    manager = Principal("u-mgr", MANAGER_ROLE)
    assert stream.consumer.consume_available(stream.bus) == []
    stream.relay.run_once()
    assert stream.consumer.consume_available(stream.bus) == ["crashed"]
    assert stream.read("pol-repair", manager) is None
    assert "pol-repair" in vectors.points
    assert "pol-repair" not in graph.docs
    assert stream.consumer.consume_available(stream.bus) == ["applied"]
    assert stream.read("pol-repair", manager) == "current allergen text"
    assert "pol-repair" in graph.docs
    assert stream.projection.committed_version("pol-repair") == stream.store.get_head("pol-repair").version


def test_quarantine_keeps_the_hash_and_drops_text():
    stream = _stream()
    secret = "patient-note-do-not-store"
    poison = build_upserted(
        doc_id="pol-poison",
        version=1,
        classification="internal",
        allowed_roles=["category_manager"],
        text=secret,
        title="Poison",
        corpus="policy",
    )
    poison["schema_version"] = 99
    assert stream.consumer.handle_one(poison) == "quarantine"
    row = stream.store.quarantine_rows()[0]
    assert secret not in str(row)
    assert row["payload"]["text_omitted"] is True
    assert row["payload"]["content_hash"]


def test_kafka_commit_is_explicit_and_redelivery_seeks_back():
    bus = KafkaBus("127.0.0.1:9092", topic="kp.test")

    class Stub:
        def __init__(self) -> None:
            self.committed = 0
            self.seeked: list[int] = []
            self.calls = 0

        async def getmany(self, timeout_ms: int, max_records: int):
            del timeout_ms, max_records
            self.calls += 1
            if self.calls > 1:
                return {}
            message = SimpleNamespace(offset=7, value=b'{"event_id":"e1"}')
            return {_TopicPartition("kp.test", 0): [message]}

        async def commit(self) -> None:
            self.committed += 1

        def seek(self, tp, offset: int) -> None:
            del tp
            self.seeked.append(offset)

        async def stop(self) -> None:
            return None

    stub = Stub()
    bus._consumer = stub
    polled = bus.poll(1)
    assert polled[0]["event_id"] == "e1"
    assert stub.committed == 0
    bus.commit()
    assert stub.committed == 1
    assert bus.commits == 1
    bus.poll(1)
    bus._rewind = [(_TopicPartition("kp.test", 0), 7)]
    bus.redeliver()
    assert stub.seeked == [7]
    bus.close()


def test_review_callback_retries_when_the_cap_defers_it(container=None):
    del container
    stream = _stream()
    calls = {"n": 0}

    def callback(event: dict) -> None:
        calls["n"] += 1
        if calls["n"] == 1:
            raise ReviewDeferred()

    stream.consumer.set_review_callback(callback)
    event = build_upserted(
        doc_id="pol-review",
        version=1,
        classification="internal",
        allowed_roles=["category_manager"],
        text="review me",
        title="Review",
        corpus="supplier-policy",
    )
    event["event_type"] = "supplier_policy.changed"
    event["supplier_id"] = "supplier-fixture"
    event["policy_version"] = 1
    event["causal_depth"] = 0
    stream.bus.publish([event])
    assert stream.consumer.consume_available(stream.bus) == ["crashed"]
    assert calls["n"] == 1
    assert stream.projection.visible("pol-review") is not None
    assert stream.consumer.consume_available(stream.bus) == ["stale"]
    assert calls["n"] == 2


def test_wire_kafka_review_uses_the_consumer_callback():
    stream = _stream()

    class Runs:
        settings = SimpleNamespace(supplier_review_max_concurrency=1, supplier_review_token_budget=8)
        registry = None
        flags = None
        store = None

        def create(self, *args, **kwargs):
            raise AssertionError("consider is not called during wiring")

    wired = wire_kafka_review(stream, Runs())  # type: ignore[arg-type]
    assert wired is not None
    assert stream.consumer._review is not None
