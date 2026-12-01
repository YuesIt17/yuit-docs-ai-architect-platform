"""Phase 9 streaming knowledge. The default ingest path is covered by the existing suite."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from kp.application.jobs import ingest_one
from kp.config import Settings
from kp.domain.nodes import DocumentNode
from kp.domain.schemas import IngestDocument
from kp.security.rbac import Principal
from kp.streaming.bounds import BoundExceeded, Bounds
from kp.streaming.bus import InMemoryBus
from kp.streaming.events import IncompatibleEvent, build_upserted, validate_event
from kp.streaming.fence import streaming_cache_key
from kp.streaming.pipeline import KnowledgeStream
from kp.streaming.projection import SingleDocWriter

COMPLIANCE = Principal("u-comp", "compliance_officer")
MANAGER = Principal("u-mgr", "category_manager")
GUEST = Principal("u-guest", "guest")


def _doc(
    doc_id: str = "pol-stream-001",
    text: str = "Shelf labels name the allergen.",
    classification: str = "internal",
):
    return DocumentNode(
        doc_id=doc_id,
        title="Shelf label policy",
        corpus="policy",
        classification=classification,
        allowed_roles=["category_manager", "compliance_officer"],
        text=text,
    )


def _stream(**kwargs) -> KnowledgeStream:
    bounds = kwargs.pop("bounds", Bounds(batch_size=8, max_batches=4, time_budget_s=5, max_concurrency=1))
    return KnowledgeStream(bounds=bounds, **kwargs)


def test_profile_off_keeps_write_through():
    assert Settings().streaming_knowledge is False

    class Store:
        def __init__(self):
            self.docs = []

        def upsert_document(self, doc, raise_on_live_error=False):
            self.docs.append(doc.doc_id)

        def upsert_entity(self, *args):
            return None

        def link_topic(self, *args):
            return None

    store = Store()
    item = IngestDocument(
        doc_id="pol-stream-001",
        title="Shelf label policy",
        corpus="policy",
        classification="internal",
        allowed_roles=["category_manager"],
        text="Shelf labels name the allergen.",
    )
    ingest_one(store, item)
    assert store.docs == ["pol-stream-001"]

    class Publisher:
        def __init__(self):
            self.docs = []

        def publish_document(self, doc):
            self.docs.append(doc.doc_id)

    publisher = Publisher()
    ingest_one(store, item, publisher=publisher)
    assert publisher.docs == ["pol-stream-001"]
    assert store.docs == ["pol-stream-001"]


def test_head_and_outbox_commit_or_roll_back_together():
    stream = _stream()
    with pytest.raises(RuntimeError, match="injected"):
        stream.publish_document(_doc(), fail_after_stage=True)
    assert stream.store.get_head("pol-stream-001") is None
    assert stream.store.outbox_in_order() == []
    head, event = stream.publish_document(_doc())
    assert head.version == 1
    assert stream.store.outbox_in_order() == [event]
    with pytest.raises(RuntimeError, match="injected"):
        stream.publish_document(_doc(text="edited"), fail_after_stage=True)
    assert stream.store.get_head("pol-stream-001").version == 1
    assert len(stream.store.outbox_in_order()) == 1


def test_schema_version_rejects_a_breaking_payload():
    event = build_upserted(
        doc_id="pol-stream-001",
        version=1,
        classification="internal",
        allowed_roles=["category_manager"],
        text="Shelf labels name the allergen.",
        title="Shelf label policy",
        corpus="policy",
    )
    assert validate_event(event)["schema_version"] == 1
    missing = dict(event)
    del missing["version"]
    with pytest.raises(IncompatibleEvent):
        validate_event(missing)
    newer = dict(event)
    newer["schema_version"] = 2
    with pytest.raises(IncompatibleEvent) as raised:
        validate_event(newer)
    assert raised.value.reason == "schema_version"


def test_relay_and_consumer_are_bounded():
    clock = _Clock()
    bus = InMemoryBus()
    stream = _stream(
        bus=bus,
        bounds=Bounds(batch_size=1, max_batches=1, time_budget_s=5, max_concurrency=1),
        clock=clock,
    )
    stream.publish_document(_doc("a"))
    stream.publish_document(_doc("b"))
    assert stream.relay.run_once() == 1
    assert len(stream.store.claim_unpublished(10)) == 1

    clock.now = 0
    jumped = _Clock()
    reentrant = _ReentrantBus(jumped)
    limited = _stream(
        bus=reentrant,
        bounds=Bounds(batch_size=1, max_batches=4, time_budget_s=1, max_concurrency=1),
        clock=jumped,
    )
    limited.publish_document(_doc("c"))
    limited.publish_document(_doc("d"))
    reentrant.relay = limited.relay
    assert limited.relay.run_once() == 1
    assert reentrant.saw_bound is True

    zero = _stream(bounds=Bounds(batch_size=4, max_batches=4, time_budget_s=0, max_concurrency=1))
    zero.publish_document(_doc("e"))
    assert zero.relay.run_once() == 0
    assert zero.consumer.consume_available(zero.bus) == []


def test_duplicate_delivery_does_not_double_apply():
    stream = _stream()
    _, event = stream.publish_document(_doc())
    assert stream.drain() == ["applied"]
    assert stream.consumer.handle_one(event) == "duplicate"
    assert stream.projection.apply_counts["pol-stream-001"] == 1
    assert stream.projection.visible("pol-stream-001")["text"] == "Shelf labels name the allergen."


def test_older_version_does_not_overwrite():
    stream = _stream()
    _, first = stream.publish_document(_doc(text="version one"))
    stream.drain()
    stream.publish_document(_doc(text="version two"))
    stream.drain()
    older = dict(first)
    older["event_id"] = "00000000-0000-4000-8000-000000000099"
    assert stream.consumer.handle_one(older) == "stale"
    assert stream.projection.visible("pol-stream-001")["text"] == "version two"
    assert stream.projection.apply_counts["pol-stream-001"] == 2


def test_qdrant_and_neo4j_updates_are_one_document():
    qdrant = _RecordingVectors()
    neo4j = _RecordingGraph()
    writer = SingleDocWriter()
    first = build_upserted(
        doc_id="doc-a",
        version=1,
        classification="internal",
        allowed_roles=["category_manager"],
        text="alpha",
        title="A",
        corpus="policy",
    )
    second = build_upserted(
        doc_id="doc-b",
        version=1,
        classification="internal",
        allowed_roles=["category_manager"],
        text="beta",
        title="B",
        corpus="policy",
    )
    writer.apply(first, qdrant, neo4j)
    writer.apply(second, qdrant, neo4j)
    assert qdrant.points["doc-a"][0].text == "alpha"
    assert qdrant.points["doc-b"][0].text == "beta"
    assert neo4j.docs["doc-a"].text == "alpha"
    assert set(neo4j.docs) == {"doc-a", "doc-b"}
    root = Path(__file__).resolve().parents[1]
    source = "\n".join(
        (root / name).read_text(encoding="utf-8")
        for name in (
            "kp/streaming/consumer.py",
            "kp/streaming/projection.py",
            "kp/streaming/relay.py",
        )
    )
    assert "replace_all(" not in source
    assert "push_all(" not in source


def test_stale_revoked_and_unauthorized_are_not_readable():
    stream = _stream()
    stream.publish_document(_doc())
    assert stream.read("pol-stream-001", MANAGER) is None
    stream.drain()
    assert stream.read("pol-stream-001", MANAGER) == "Shelf labels name the allergen."
    assert stream.read("pol-stream-001", GUEST) is None
    stream.projection.docs["pol-stream-001"]["version"] = 0
    assert stream.read("pol-stream-001", MANAGER) is None


def test_crash_before_commit_redelivers_once_and_stays_unauthorized():
    stream = _stream()
    _, event = stream.publish_document(_doc())
    stream.relay.run_once()
    stream.consumer.crash_before_commit = True
    assert stream.consumer.consume_available(stream.bus) == ["crashed"]
    assert stream.projection.has_pending()
    assert stream.read("pol-stream-001", MANAGER) is None
    assert stream.consumer.consume_available(stream.bus) == ["applied"]
    assert stream.consumer.handle_one(event) == "duplicate"
    assert stream.projection.apply_counts["pol-stream-001"] == 1
    assert stream.read("pol-stream-001", MANAGER) == "Shelf labels name the allergen."


def test_replay_rebuilds_up_to_the_recorded_head():
    stream = _stream()
    stream.publish_document(_doc(text="version one"))
    stream.publish_document(_doc(text="version two"))
    stream.drain()
    stream.projection.reset()
    assert stream.read("pol-stream-001", MANAGER) is None
    rebuilt = stream.replay()
    assert rebuilt.visible("pol-stream-001")["text"] == "version two"
    assert rebuilt.committed_version("pol-stream-001") == stream.store.get_head("pol-stream-001").version


def test_revoke_is_denied_while_the_consumer_is_stopped():
    stream = _stream()
    stream.publish_document(_doc())
    stream.drain()
    assert stream.read("pol-stream-001", MANAGER)
    with pytest.raises(PermissionError):
        stream.revoke_document("pol-stream-001", MANAGER)
    stream.revoke_document("pol-stream-001", COMPLIANCE)
    assert stream.read("pol-stream-001", COMPLIANCE) is None
    assert stream.projection.visible("pol-stream-001") is not None
    stream.drain()
    assert stream.read("pol-stream-001", COMPLIANCE) is None
    assert stream.projection.committed_version("pol-stream-001") == stream.store.get_head("pol-stream-001").version


def test_poison_is_quarantined_without_blocking_and_can_be_rolled_back():
    stream = _stream()
    stream.publish_document(_doc("keep-a", text="alpha"))
    stream.publish_document(_doc("keep-b", text="beta"))
    events = stream.store.outbox_in_order()
    poison = {"schema_version": 99, "event_type": "document.upserted", "event_id": "poison-1"}
    outcomes = [
        stream.consumer.handle_one(events[0]),
        stream.consumer.handle_one(poison),
        stream.consumer.handle_one(events[1]),
    ]
    assert outcomes == ["applied", "quarantine", "applied"]
    assert stream.projection.visible("keep-b")["text"] == "beta"
    assert stream.store.offset("projection", "outbox") == 3
    rows = stream.store.quarantine_rows()
    assert rows[0]["reason"] == "schema_version"
    assert stream.store.rollback_quarantine(rows[0]["event_id"]) is True
    assert stream.store.quarantine_rows() == []
    assert stream.projection.visible("keep-a")["text"] == "alpha"
    assert stream.store.offset("projection", "outbox") == 3


def test_freshness_is_measured_from_commit_to_authorized_read(capsys):
    stream = _stream()
    started = time.perf_counter()
    stream.publish_document(_doc())
    stream.drain()
    text = stream.read("pol-stream-001", MANAGER)
    elapsed_ms = (time.perf_counter() - started) * 1000
    assert text == "Shelf labels name the allergen."
    assert elapsed_ms >= 0
    scratch = Path(__file__).resolve().parents[3] / "tmp"
    scratch.mkdir(exist_ok=True)
    (scratch / "phase9-freshness.txt").write_text(f"{elapsed_ms:.3f}\n", encoding="utf-8")
    print(f"PHASE9_FRESHNESS_MS={elapsed_ms:.3f}")
    captured = capsys.readouterr()
    assert "PHASE9_FRESHNESS_MS=" in captured.out


def test_revoke_misses_a_cached_answer_for_the_previous_version():
    stream = _stream()
    stream.publish_document(_doc())
    stream.drain()
    assert stream.read("pol-stream-001", MANAGER, model="mock-graph-rag", prompt_version="v1", use_cache=True)
    old_head = stream.store.get_head("pol-stream-001")
    old_key = streaming_cache_key(
        knowledge_version=old_head.version,
        model="mock-graph-rag",
        prompt_version="v1",
        role="category_manager",
        doc_id="pol-stream-001",
    )
    stream.revoke_document("pol-stream-001", COMPLIANCE)
    new_head = stream.store.get_head("pol-stream-001")
    assert stream.cache.get(old_key, head=new_head) is None
    assert stream.read("pol-stream-001", MANAGER, use_cache=True) is None


def test_migration_does_not_use_the_unused_public_outbox():
    sql_path = Path(__file__).resolve().parents[1] / "kp/streaming/migrations/001_streaming_knowledge.sql"
    sql = sql_path.read_text(encoding="utf-8")
    assert "CREATE SCHEMA IF NOT EXISTS streaming_knowledge" in sql
    assert "CREATE TABLE IF NOT EXISTS streaming_knowledge.outbox" in sql
    assert "CREATE TABLE IF NOT EXISTS outbox (" not in sql


class _Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class _ReentrantBus(InMemoryBus):
    def __init__(self, clock: _Clock):
        super().__init__()
        self.clock = clock
        self.relay = None
        self.saw_bound = False

    def publish(self, records):
        super().publish(records)
        self.clock.now = 10
        if self.relay is not None and not self.saw_bound:
            with pytest.raises(BoundExceeded):
                self.relay.run_once()
            self.saw_bound = True


class _RecordingVectors:
    def __init__(self):
        self.points = {}

    def delete_by_doc_id(self, doc_id):
        self.points.pop(doc_id, None)

    def upsert_chunk(self, chunk, doc):
        assert chunk.doc_id == doc.doc_id
        self.points.setdefault(doc.doc_id, []).append(chunk)

    def replace_all(self, *args, **kwargs):
        raise AssertionError("replace_all")


class _RecordingGraph:
    def __init__(self):
        self.docs = {}

    def upsert_document(self, doc):
        self.docs[doc.doc_id] = doc

    def delete_document(self, doc_id):
        self.docs.pop(doc_id, None)

    def push_all(self, *args, **kwargs):
        raise AssertionError("push_all")
