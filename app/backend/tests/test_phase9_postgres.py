"""Postgres head and outbox. Skips unless TEST_POSTGRES_DSN is set."""

from __future__ import annotations

import os

import pytest

from kp.domain.nodes import DocumentNode
from kp.streaming.store import PostgresStreamingStore

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_POSTGRES_DSN"), reason="needs TEST_POSTGRES_DSN")


def _doc(text: str = "Shelf labels name the allergen.") -> DocumentNode:
    return DocumentNode(
        doc_id="pol-stream-pg",
        title="Shelf label policy",
        corpus="policy",
        classification="internal",
        allowed_roles=["category_manager", "compliance_officer"],
        text=text,
    )


def test_postgres_head_and_outbox_roll_back_together():
    store = PostgresStreamingStore(os.environ["TEST_POSTGRES_DSN"])
    store.ensure()
    store.reset_for_tests()
    with pytest.raises(RuntimeError, match="injected"):
        store.publish_upsert(_doc(), fail_after_stage=True)
    assert store.get_head("pol-stream-pg") is None
    assert store.outbox_in_order() == []
    head, event = store.publish_upsert(_doc())
    assert head.version == 1
    assert store.outbox_in_order()[0]["event_id"] == event["event_id"]
    store.close()
