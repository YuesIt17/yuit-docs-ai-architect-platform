"""Incremental projection for one document at a time.

`replace_all` and `push_all` are not called. A staged write is invisible until commit.
"""

from __future__ import annotations

from typing import Any

from kp.domain.nodes import ChunkNode, DocumentNode


class IncrementalProjection:
    """In-memory Qdrant points and Neo4j document nodes, keyed only by doc_id."""

    def __init__(self) -> None:
        self.docs: dict[str, dict[str, Any]] = {}
        self._pending: dict[str, Any] | None = None
        self.qdrant_doc_ids: list[str] = []
        self.neo4j_doc_ids: list[str] = []
        self.apply_counts: dict[str, int] = {}

    def committed_version(self, doc_id: str) -> int | None:
        row = self.docs.get(doc_id)
        if row is None:
            return None
        return int(row["version"])

    def visible(self, doc_id: str) -> dict[str, Any] | None:
        row = self.docs.get(doc_id)
        if row is None or row.get("removed"):
            return None
        return row

    def stage(self, event: dict[str, Any]) -> None:
        self._pending = event

    def commit_pending(self) -> None:
        event = self._pending
        if event is None:
            return
        doc_id = str(event["doc_id"])
        existing = self.docs.get(doc_id)
        if existing is not None and existing.get("event_id") == event["event_id"]:
            self._pending = None
            return
        if existing is not None and int(existing["version"]) > int(event["version"]):
            self._pending = None
            return
        removed = event["event_type"] == "document.revoked" or event.get("status") == "revoked"
        self.docs[doc_id] = {
            "event_id": event["event_id"],
            "version": int(event["version"]),
            "removed": removed,
            "text": None if removed else event.get("text", ""),
            "classification": event.get("classification") or (existing or {}).get("classification", ""),
            "allowed_roles": list(event.get("allowed_roles") or (existing or {}).get("allowed_roles") or []),
            "status": "revoked" if removed else "published",
            "title": event.get("title") or (existing or {}).get("title", ""),
            "corpus": event.get("corpus") or (existing or {}).get("corpus", ""),
            "content_hash": event.get("content_hash") or (existing or {}).get("content_hash", ""),
            "supplier_id": event.get("supplier_id"),
        }
        self.qdrant_doc_ids.append(doc_id)
        self.neo4j_doc_ids.append(doc_id)
        self.apply_counts[doc_id] = self.apply_counts.get(doc_id, 0) + 1
        self._pending = None

    def has_pending(self) -> bool:
        return self._pending is not None

    def reset(self) -> None:
        self.docs.clear()
        self._pending = None
        self.qdrant_doc_ids.clear()
        self.neo4j_doc_ids.clear()
        self.apply_counts.clear()


class SingleDocWriter:
    """Live Qdrant and Neo4j updates for exactly one doc_id."""

    def apply(self, event: dict[str, Any], qdrant, neo4j) -> None:
        doc = _document_from_event(event)
        if event["event_type"] == "document.revoked" or event.get("status") == "revoked":
            qdrant.delete_by_doc_id(doc.doc_id)
            neo4j.delete_document(doc.doc_id)
            return
        qdrant.delete_by_doc_id(doc.doc_id)
        for chunk in _chunks(event):
            if chunk.doc_id != doc.doc_id:
                raise RuntimeError("refusing a chunk for a different document")
            qdrant.upsert_chunk(chunk, doc)
        neo4j.upsert_document(doc)


def _document_from_event(event: dict[str, Any]) -> DocumentNode:
    return DocumentNode(
        doc_id=str(event["doc_id"]),
        title=str(event.get("title") or event["doc_id"]),
        corpus=str(event.get("corpus") or "policy"),
        classification=str(event.get("classification") or "internal"),
        allowed_roles=list(event.get("allowed_roles") or []),
        text=str(event.get("text") or ""),
    )


def _chunks(event: dict[str, Any]) -> list[ChunkNode]:
    text = str(event.get("text") or "")
    return [
        ChunkNode(
            chunk_id=f"{event['doc_id']}::c0",
            doc_id=str(event["doc_id"]),
            text=text,
            embedding=[1.0, 0.0, 0.0],
        )
    ]
