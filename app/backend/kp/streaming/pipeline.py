"""Streaming write path, bounded drain, fenced read, and replay."""

from __future__ import annotations

import time
from collections.abc import Callable

from kp.config import Settings
from kp.domain.nodes import DocumentNode
from kp.security.rbac import Principal
from kp.streaming.bounds import Bounds
from kp.streaming.bus import InMemoryBus, KafkaBus
from kp.streaming.consumer import Consumer
from kp.streaming.enrich import project_supplier
from kp.streaming.events import IncompatibleEvent, validate_event
from kp.streaming.fence import VersionedCache, authorize_streaming_read, streaming_cache_key
from kp.streaming.projection import IncrementalProjection
from kp.streaming.relay import Relay
from kp.streaming.store import DocumentHead, MemoryStreamingStore, PostgresStreamingStore


class StreamingDenied(PermissionError):
    """revoke_document is restricted to a compliance officer."""


class KnowledgeStream:
    """Optional path. Callers keep write-through when this object is not wired."""

    def __init__(
        self,
        store=None,
        bus=None,
        projection: IncrementalProjection | None = None,
        bounds: Bounds | None = None,
        *,
        clock: Callable[[], float] | None = None,
    ):
        self.store = store or MemoryStreamingStore()
        self.bus = bus or InMemoryBus()
        self.projection = projection or IncrementalProjection()
        self.bounds = bounds or Bounds()
        self.clock = clock or time.monotonic
        self.relay = Relay(self.store, self.bus, self.bounds, clock=self.clock)
        self.consumer = Consumer(self.store, self.projection, self.bounds, clock=self.clock)
        self.consumer.set_supplier_handler(lambda event: project_supplier(self.store, event))
        self.cache = VersionedCache()

    def publish_document(
        self,
        doc: DocumentNode,
        *,
        entities: list[dict[str, str]] | None = None,
        topics: list[str] | None = None,
        supplier_id: str | None = None,
        fail_after_stage: bool = False,
    ) -> tuple[DocumentHead, dict]:
        entities = entities or _entities_from_metadata(doc)
        return self.store.publish_upsert(
            doc,
            entities=entities,
            topics=topics,
            supplier_id=supplier_id,
            fail_after_stage=fail_after_stage,
        )

    def revoke_document(self, doc_id: str, principal: Principal, *, fail_after_stage: bool = False):
        if principal.role != "compliance_officer":
            raise StreamingDenied("revoke_document requires compliance_officer")
        return self.store.publish_revoke(doc_id, fail_after_stage=fail_after_stage)

    def drain(self) -> list[str]:
        self.relay.run_once()
        return self.consumer.consume_available(self.bus)

    def read(
        self,
        doc_id: str,
        principal: Principal,
        *,
        model: str = "mock-graph-rag",
        prompt_version: str = "v1",
        use_cache: bool = False,
    ) -> str | None:
        head = self.store.get_head(doc_id)
        if use_cache and head is not None:
            key = streaming_cache_key(
                knowledge_version=head.version,
                model=model,
                prompt_version=prompt_version,
                role=principal.role,
                doc_id=doc_id,
            )
            cached = self.cache.get(key, head=head)
            if cached is not None:
                return cached
        if not authorize_streaming_read(head, self.projection.committed_version(doc_id), principal):
            return None
        visible = self.projection.visible(doc_id)
        if visible is None or head is None:
            return None
        text = visible.get("text")
        if use_cache and isinstance(text, str):
            key = streaming_cache_key(
                knowledge_version=head.version,
                model=model,
                prompt_version=prompt_version,
                role=principal.role,
                doc_id=doc_id,
            )
            self.cache.put(key, text, head=head)
        return text if isinstance(text, str) else None

    def replay(self) -> IncrementalProjection:
        """Fold the outbox onto a fresh projection, stopping at each recorded head version."""
        rebuilt = IncrementalProjection()
        for raw in self.store.outbox_in_order():
            try:
                event = validate_event(raw)
            except IncompatibleEvent:
                continue
            head = self.store.get_head(event["doc_id"])
            if head is None or int(event["version"]) > int(head.version):
                continue
            current = rebuilt.committed_version(event["doc_id"])
            if current is not None and int(event["version"]) <= current:
                continue
            rebuilt.stage(event)
            rebuilt.commit_pending()
        return rebuilt


def build_knowledge_stream(settings: Settings) -> KnowledgeStream:
    if not settings.streaming_knowledge:
        raise RuntimeError("STREAMING_KNOWLEDGE is off")
    if settings.streaming_backend == "postgres":
        store = PostgresStreamingStore(settings.postgres_dsn)
    else:
        store = MemoryStreamingStore()
    if settings.kafka_bootstrap_servers:
        bus = KafkaBus(settings.kafka_bootstrap_servers)
    else:
        bus = InMemoryBus()
    bounds = Bounds(
        batch_size=settings.streaming_batch_size,
        max_batches=settings.streaming_max_batches,
        time_budget_s=settings.streaming_time_budget_seconds,
        max_concurrency=settings.streaming_max_concurrency,
    )
    return KnowledgeStream(store=store, bus=bus, bounds=bounds)


def _entities_from_metadata(doc: DocumentNode) -> list[dict[str, str]] | None:
    raw = doc.metadata.get("entities") if doc.metadata else None
    if not isinstance(raw, list):
        return None
    return [item for item in raw if isinstance(item, dict)]
