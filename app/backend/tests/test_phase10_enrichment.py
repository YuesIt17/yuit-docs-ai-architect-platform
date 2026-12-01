"""Phase 10: one supplier-policy join on the Python consumer."""

from __future__ import annotations

import time
import tracemalloc
from pathlib import Path

from kp.domain.nodes import DocumentNode
from kp.interop.supplier_corpus import load_supplier_corpus
from kp.security.rbac import Principal
from kp.streaming.bounds import Bounds
from kp.streaming.enrich import replay_supplier_links
from kp.streaming.events import SUPPLIER_CHANGED
from kp.streaming.pipeline import KnowledgeStream

MANAGER = Principal("u-mgr", "category_manager")
COMPLIANCE = Principal("u-comp", "compliance_officer")
SUPPLIER = "supplier-fixture"


def _policy(text: str | None = None) -> DocumentNode:
    source = next(item for item in load_supplier_corpus() if item.doc_id == "sup-pol-002")
    return DocumentNode(
        doc_id=source.doc_id,
        title=source.title,
        corpus="supplier-policy",
        classification=source.classification,
        allowed_roles=list(source.allowed_roles),
        text=source.text if text is None else text,
    )


def _stream() -> KnowledgeStream:
    return KnowledgeStream(bounds=Bounds(batch_size=8, max_batches=4, time_budget_s=5, max_concurrency=1))


def test_one_outbox_event_writes_one_join_row():
    source = next(item for item in load_supplier_corpus() if item.doc_id == "sup-pol-002")
    stream = _stream()
    head, event = stream.publish_document(_policy(), supplier_id=SUPPLIER)
    assert event["event_type"] == SUPPLIER_CHANGED
    assert event["text"] == source.text
    assert len(stream.store.outbox_in_order()) == 1
    stream.drain()
    link = stream.store.supplier_link(SUPPLIER)
    assert link["doc_id"] == "sup-pol-002"
    assert link["policy_version"] == head.version
    assert link["status"] == "published"
    assert stream.read("sup-pol-002", MANAGER) == source.text


def test_stale_duplicate_and_revoked_do_not_keep_a_published_link():
    stream = _stream()
    _, first = stream.publish_document(_policy(), supplier_id=SUPPLIER)
    stream.drain()
    stream.publish_document(_policy(), supplier_id=SUPPLIER)
    stream.drain()
    older = dict(first)
    older["event_id"] = "00000000-0000-4000-8000-0000000000aa"
    assert stream.consumer.handle_one(older) == "stale"
    assert stream.store.supplier_link(SUPPLIER)["policy_version"] == 2
    assert stream.consumer.handle_one(stream.store.outbox_in_order()[-1]) == "duplicate"
    assert stream.store.supplier_link(SUPPLIER)["policy_version"] == 2
    stream.revoke_document("sup-pol-002", COMPLIANCE)
    stream.drain()
    link = stream.store.supplier_link(SUPPLIER)
    assert link["status"] == "revoked"
    assert link["policy_version"] == 3
    assert stream.read("sup-pol-002", MANAGER, use_cache=True) is None


def test_replay_rebuilds_the_join_up_to_the_head():
    stream = _stream()
    stream.publish_document(_policy(), supplier_id=SUPPLIER)
    stream.drain()
    rebuilt = replay_supplier_links(stream.store)
    live = stream.store.supplier_link(SUPPLIER)
    again = rebuilt.supplier_link(SUPPLIER)
    assert again["doc_id"] == live["doc_id"]
    assert again["policy_version"] == live["policy_version"]
    assert again["status"] == "published"
    assert again["policy_version"] == stream.store.get_head("sup-pol-002").version


def test_rejected_processors_are_not_dependencies():
    text = Path("pyproject.toml").read_text(encoding="utf-8").casefold()
    assert "debezium" not in text
    assert "apicurio" not in text
    assert "flink" not in text


def test_python_join_records_lag_cpu_and_memory():
    samples = 2000
    stream = KnowledgeStream(bounds=Bounds(batch_size=2000, max_batches=2, time_budget_s=30, max_concurrency=1))
    tracemalloc.start()
    cpu_started = time.process_time()
    wall_started = time.perf_counter()
    for index in range(samples):
        stream.publish_document(_policy(), supplier_id=f"{SUPPLIER}-{index}")
    stream.drain()
    assert stream.store.supplier_link(f"{SUPPLIER}-{samples - 1}")["status"] == "published"
    wall_ms = (time.perf_counter() - wall_started) * 1000
    cpu_ms = (time.process_time() - cpu_started) * 1000
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    scratch = Path(__file__).resolve().parents[3] / "tmp"
    scratch.mkdir(exist_ok=True)
    (scratch / "phase10-metrics.txt").write_text(
        f"samples={samples}\nwall_ms={wall_ms:.3f}\ncpu_ms={cpu_ms:.3f}\ntracemalloc_peak_bytes={peak}\n",
        encoding="utf-8",
    )
    assert wall_ms >= 0
    assert peak > 0
