"""Authoritative document head and outbox. One transaction writes both, or neither."""

from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from kp.domain.nodes import DocumentNode
from kp.streaming.events import (
    build_revoked,
    build_supplier_changed,
    build_upserted,
    content_hash,
)

_MIGRATIONS = Path(__file__).resolve().parent / "migrations"
_ADVISORY_LOCK = 6150017


class StreamingStoreError(RuntimeError):
    """The authoritative store could not commit."""


@dataclass(frozen=True)
class DocumentHead:
    doc_id: str
    version: int
    classification: str
    allowed_roles: tuple[str, ...]
    content_hash: str
    status: str
    title: str
    corpus: str
    text: str


def _head_from_document(doc: DocumentNode, version: int, status: str) -> DocumentHead:
    return DocumentHead(
        doc_id=doc.doc_id,
        version=version,
        classification=doc.classification,
        allowed_roles=tuple(doc.allowed_roles),
        content_hash=content_hash(doc.text),
        status=status,
        title=doc.title,
        corpus=doc.corpus,
        text=doc.text,
    )


def _event_for(head: DocumentHead, *, supplier_id: str | None, entities, topics, event_id) -> dict[str, Any]:
    if head.status == "revoked":
        return build_revoked(doc_id=head.doc_id, version=head.version, event_id=event_id)
    if supplier_id:
        return build_supplier_changed(
            doc_id=head.doc_id,
            version=head.version,
            supplier_id=supplier_id,
            classification=head.classification,
            allowed_roles=list(head.allowed_roles),
            text=head.text,
            title=head.title,
            corpus=head.corpus,
            event_id=event_id,
        )
    return build_upserted(
        doc_id=head.doc_id,
        version=head.version,
        classification=head.classification,
        allowed_roles=list(head.allowed_roles),
        text=head.text,
        title=head.title,
        corpus=head.corpus,
        event_id=event_id,
        entities=entities,
        topics=topics,
    )


class MemoryStreamingStore:
    """Process-local stand-in for the Postgres transaction. A restart drops it."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._heads: dict[str, DocumentHead] = {}
        self._outbox: list[dict[str, Any]] = []
        self._applied: dict[str, int] = {}
        self._quarantine: dict[str, dict[str, Any]] = {}
        self._offsets: dict[tuple[str, str], int] = {}
        self._links: dict[str, dict[str, Any]] = {}

    def publish_upsert(
        self,
        doc: DocumentNode,
        *,
        entities: list[dict[str, str]] | None = None,
        topics: list[str] | None = None,
        supplier_id: str | None = None,
        fail_after_stage: bool = False,
        event_id: str | None = None,
    ) -> tuple[DocumentHead, dict[str, Any]]:
        with self._lock:
            current = self._heads.get(doc.doc_id)
            version = 1 if current is None else current.version + 1
            head = _head_from_document(doc, version, "published")
            event = _event_for(head, supplier_id=supplier_id, entities=entities, topics=topics, event_id=event_id)
            if fail_after_stage:
                raise RuntimeError("injected")
            self._heads[doc.doc_id] = head
            self._outbox.append({"payload": event, "published_at": None, "created_at": datetime.now(UTC)})
            return head, event

    def publish_revoke(
        self,
        doc_id: str,
        *,
        fail_after_stage: bool = False,
        event_id: str | None = None,
    ) -> tuple[DocumentHead, dict[str, Any]]:
        with self._lock:
            current = self._heads.get(doc_id)
            if current is None:
                raise KeyError(doc_id)
            head = DocumentHead(
                doc_id=current.doc_id,
                version=current.version + 1,
                classification=current.classification,
                allowed_roles=current.allowed_roles,
                content_hash=current.content_hash,
                status="revoked",
                title=current.title,
                corpus=current.corpus,
                text=current.text,
            )
            event = build_revoked(doc_id=doc_id, version=head.version, event_id=event_id)
            if fail_after_stage:
                raise RuntimeError("injected")
            self._heads[doc_id] = head
            self._outbox.append({"payload": event, "published_at": None, "created_at": datetime.now(UTC)})
            return head, event

    def get_head(self, doc_id: str) -> DocumentHead | None:
        with self._lock:
            return self._heads.get(doc_id)

    def revoke_links_for_document(self, doc_id: str, version: int) -> None:
        with self._lock:
            for link in self._links.values():
                if link["doc_id"] == doc_id and int(version) >= int(link["policy_version"]):
                    link["status"] = "revoked"
                    link["policy_version"] = int(version)

    def claim_unpublished(self, limit: int) -> list[dict[str, Any]]:
        with self._lock:
            rows = [row["payload"] for row in self._outbox if row["published_at"] is None]
            return rows[:limit]

    def mark_published(self, event_ids: list[str]) -> None:
        wanted = set(event_ids)
        with self._lock:
            now = datetime.now(UTC)
            for row in self._outbox:
                if row["payload"]["event_id"] in wanted:
                    row["published_at"] = now

    def outbox_in_order(self) -> list[dict[str, Any]]:
        with self._lock:
            return [row["payload"] for row in self._outbox]

    def already_applied(self, event_id: str) -> bool:
        with self._lock:
            return event_id in self._applied

    def mark_applied(self, event_id: str, version: int) -> None:
        with self._lock:
            self._applied.setdefault(event_id, version)

    def advance_offset(self, consumer_id: str, partition_key: str) -> int:
        with self._lock:
            key = (consumer_id, partition_key)
            self._offsets[key] = self._offsets.get(key, 0) + 1
            return self._offsets[key]

    def offset(self, consumer_id: str, partition_key: str) -> int:
        with self._lock:
            return self._offsets.get((consumer_id, partition_key), 0)

    def quarantine(self, payload: Any, reason: str) -> str:
        event_id = _quarantine_id(payload)
        with self._lock:
            self._quarantine.setdefault(
                event_id,
                {"event_id": event_id, "reason": reason, "payload": payload},
            )
            return event_id

    def quarantine_rows(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._quarantine.values())

    def rollback_quarantine(self, event_id: str) -> bool:
        """Drop one poison row. Applied events and later offsets stay."""
        with self._lock:
            return self._quarantine.pop(event_id, None) is not None

    def put_supplier_link(self, supplier_id: str, doc_id: str, policy_version: int, event_id: str, status: str) -> bool:
        """Write the join row when the incoming version is newer. False means it was ignored."""
        with self._lock:
            current = self._links.get(supplier_id)
            if current is not None and int(policy_version) < int(current["policy_version"]):
                return False
            if current is not None and current["event_id"] == event_id:
                return False
            self._links[supplier_id] = {
                "supplier_id": supplier_id,
                "doc_id": doc_id,
                "policy_version": policy_version,
                "event_id": event_id,
                "status": status,
            }
            return True

    def supplier_link(self, supplier_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._links.get(supplier_id)
            return None if row is None else dict(row)


def _quarantine_id(payload: Any) -> str:
    if isinstance(payload, dict) and isinstance(payload.get("event_id"), str) and payload["event_id"]:
        return payload["event_id"]
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class PostgresStreamingStore:
    """Durable head and outbox. Connections open on first use."""

    def __init__(self, dsn: str):
        from kp.infrastructure.session_memory import psycopg_dsn

        self._dsn = psycopg_dsn(dsn)
        self._pool = None
        self._ready = False

    def ensure(self) -> None:
        if self._ready:
            return
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        if self._pool is None:
            self._pool = ConnectionPool(
                conninfo=self._dsn,
                min_size=1,
                max_size=4,
                timeout=5,
                open=False,
                kwargs={"row_factory": dict_row},
            )
        if self._pool.closed:
            self._pool.open(wait=True, timeout=5)
        self._migrate()
        self._ready = True

    def close(self) -> None:
        if self._pool is not None and not self._pool.closed:
            self._pool.close()

    def publish_upsert(
        self,
        doc: DocumentNode,
        *,
        entities: list[dict[str, str]] | None = None,
        topics: list[str] | None = None,
        supplier_id: str | None = None,
        fail_after_stage: bool = False,
        event_id: str | None = None,
    ) -> tuple[DocumentHead, dict[str, Any]]:
        self.ensure()
        with self._pool.connection() as conn, conn.transaction():
            current = _lock_head(conn, doc.doc_id)
            version = 1 if current is None else int(current.version) + 1
            head = _head_from_document(doc, version, "published")
            event = _event_for(head, supplier_id=supplier_id, entities=entities, topics=topics, event_id=event_id)
            _write_head_and_event(conn, head, event)
            if fail_after_stage:
                raise RuntimeError("injected")
        return head, event

    def publish_revoke(
        self,
        doc_id: str,
        *,
        fail_after_stage: bool = False,
        event_id: str | None = None,
    ) -> tuple[DocumentHead, dict[str, Any]]:
        self.ensure()
        with self._pool.connection() as conn, conn.transaction():
            current = _lock_head(conn, doc_id)
            if current is None:
                raise KeyError(doc_id)
            head = DocumentHead(
                doc_id=current.doc_id,
                version=current.version + 1,
                classification=current.classification,
                allowed_roles=current.allowed_roles,
                content_hash=current.content_hash,
                status="revoked",
                title=current.title,
                corpus=current.corpus,
                text=current.text,
            )
            event = build_revoked(doc_id=doc_id, version=head.version, event_id=event_id)
            _write_head_and_event(conn, head, event)
            if fail_after_stage:
                raise RuntimeError("injected")
        return head, event

    def revoke_links_for_document(self, doc_id: str, version: int) -> None:
        self.ensure()
        with self._pool.connection() as conn:
            conn.execute(
                """
                UPDATE streaming_knowledge.supplier_policy_links
                SET status = 'revoked', policy_version = %s, updated_at = now()
                WHERE doc_id = %s AND policy_version <= %s
                """,
                (version, doc_id, version),
            )
            conn.commit()

    def get_head(self, doc_id: str) -> DocumentHead | None:
        self.ensure()
        with self._pool.connection() as conn:
            row = conn.execute(
                "SELECT * FROM streaming_knowledge.document_heads WHERE doc_id = %s",
                (doc_id,),
            ).fetchone()
        return None if row is None else _map_head(row)

    def claim_unpublished(self, limit: int) -> list[dict[str, Any]]:
        self.ensure()
        with self._pool.connection() as conn:
            rows = conn.execute(
                """
                SELECT payload FROM streaming_knowledge.outbox
                WHERE published_at IS NULL
                ORDER BY created_at, event_id
                LIMIT %s
                """,
                (limit,),
            ).fetchall()
        return [row["payload"] for row in rows]

    def mark_published(self, event_ids: list[str]) -> None:
        if not event_ids:
            return
        self.ensure()
        with self._pool.connection() as conn:
            conn.execute(
                """
                UPDATE streaming_knowledge.outbox
                SET published_at = now()
                WHERE event_id = ANY(%s) AND published_at IS NULL
                """,
                ([UUID(item) for item in event_ids],),
            )
            conn.commit()

    def outbox_in_order(self) -> list[dict[str, Any]]:
        self.ensure()
        with self._pool.connection() as conn:
            rows = conn.execute(
                "SELECT payload FROM streaming_knowledge.outbox ORDER BY created_at, event_id"
            ).fetchall()
        return [row["payload"] for row in rows]

    def already_applied(self, event_id: str) -> bool:
        self.ensure()
        with self._pool.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM streaming_knowledge.applied_events WHERE event_id = %s",
                (UUID(event_id),),
            ).fetchone()
        return row is not None

    def mark_applied(self, event_id: str, version: int) -> None:
        self.ensure()
        with self._pool.connection() as conn:
            conn.execute(
                """
                INSERT INTO streaming_knowledge.applied_events (event_id, consumer_id, applied_version)
                VALUES (%s, 'projection', %s)
                ON CONFLICT DO NOTHING
                """,
                (UUID(event_id), version),
            )
            conn.commit()

    def advance_offset(self, consumer_id: str, partition_key: str) -> int:
        self.ensure()
        with self._pool.connection() as conn:
            row = conn.execute(
                """
                INSERT INTO streaming_knowledge.consumer_offsets (consumer_id, partition_key, offset_value)
                VALUES (%s, %s, 1)
                ON CONFLICT (consumer_id, partition_key)
                DO UPDATE SET offset_value = streaming_knowledge.consumer_offsets.offset_value + 1
                RETURNING offset_value
                """,
                (consumer_id, partition_key),
            ).fetchone()
            conn.commit()
        return int(row["offset_value"])

    def offset(self, consumer_id: str, partition_key: str) -> int:
        self.ensure()
        with self._pool.connection() as conn:
            row = conn.execute(
                """
                SELECT offset_value FROM streaming_knowledge.consumer_offsets
                WHERE consumer_id = %s AND partition_key = %s
                """,
                (consumer_id, partition_key),
            ).fetchone()
        return 0 if row is None else int(row["offset_value"])

    def quarantine(self, payload: Any, reason: str) -> str:
        from psycopg.types.json import Jsonb

        event_id = _quarantine_id(payload)
        self.ensure()
        with self._pool.connection() as conn:
            conn.execute(
                """
                INSERT INTO streaming_knowledge.quarantine (event_id, reason, payload)
                VALUES (%s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                (event_id, reason, Jsonb(payload) if isinstance(payload, dict) else Jsonb({"raw": str(payload)})),
            )
            conn.commit()
        return event_id

    def quarantine_rows(self) -> list[dict[str, Any]]:
        self.ensure()
        with self._pool.connection() as conn:
            rows = conn.execute(
                "SELECT event_id, reason, payload FROM streaming_knowledge.quarantine ORDER BY created_at"
            ).fetchall()
        return [dict(row) for row in rows]

    def rollback_quarantine(self, event_id: str) -> bool:
        self.ensure()
        with self._pool.connection() as conn:
            row = conn.execute(
                "DELETE FROM streaming_knowledge.quarantine WHERE event_id = %s RETURNING event_id",
                (event_id,),
            ).fetchone()
            conn.commit()
        return row is not None

    def put_supplier_link(self, supplier_id: str, doc_id: str, policy_version: int, event_id: str, status: str) -> bool:
        self.ensure()
        with self._pool.connection() as conn, conn.transaction():
            current = conn.execute(
                """
                SELECT policy_version, event_id
                FROM streaming_knowledge.supplier_policy_links
                WHERE supplier_id = %s
                FOR UPDATE
                """,
                (supplier_id,),
            ).fetchone()
            if current is not None and int(policy_version) < int(current["policy_version"]):
                return False
            if current is not None and str(current["event_id"]) == event_id:
                return False
            conn.execute(
                """
                INSERT INTO streaming_knowledge.supplier_policy_links (
                    supplier_id, doc_id, policy_version, event_id, status
                ) VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (supplier_id) DO UPDATE SET
                    doc_id = EXCLUDED.doc_id,
                    policy_version = EXCLUDED.policy_version,
                    event_id = EXCLUDED.event_id,
                    status = EXCLUDED.status,
                    updated_at = now()
                """,
                (supplier_id, doc_id, policy_version, UUID(event_id), status),
            )
        return True

    def supplier_link(self, supplier_id: str) -> dict[str, Any] | None:
        self.ensure()
        with self._pool.connection() as conn:
            row = conn.execute(
                "SELECT * FROM streaming_knowledge.supplier_policy_links WHERE supplier_id = %s",
                (supplier_id,),
            ).fetchone()
        if row is None:
            return None
        mapped = dict(row)
        mapped["event_id"] = str(mapped["event_id"])
        return mapped

    def reset_for_tests(self) -> None:
        self.ensure()
        with self._pool.connection() as conn:
            conn.execute(
                """
                TRUNCATE streaming_knowledge.supplier_policy_links,
                         streaming_knowledge.quarantine,
                         streaming_knowledge.applied_events,
                         streaming_knowledge.consumer_offsets,
                         streaming_knowledge.outbox,
                         streaming_knowledge.document_heads
                """
            )
            conn.commit()

    def _migrate(self) -> None:
        sql_paths = sorted(_MIGRATIONS.glob("*.sql"))
        with self._pool.connection() as conn:
            conn.execute("SELECT pg_advisory_lock(%s)", (_ADVISORY_LOCK,))
            try:
                for path in sql_paths:
                    if path.name.endswith("_down.sql"):
                        continue
                    version = path.name.split("_", 1)[0]
                    conn.execute(path.read_text(encoding="utf-8"), prepare=False)
                    conn.execute(
                        """
                        INSERT INTO streaming_knowledge.schema_migrations (version)
                        VALUES (%s)
                        ON CONFLICT DO NOTHING
                        """,
                        (version,),
                    )
                conn.commit()
            finally:
                conn.execute("SELECT pg_advisory_unlock(%s)", (_ADVISORY_LOCK,))
                conn.commit()


def drop_streaming_schema(dsn: str) -> None:
    """Drop only `streaming_knowledge`. Refuses to run unless STREAMING_MIGRATION_DOWN=1."""
    if os.environ.get("STREAMING_MIGRATION_DOWN") != "1":
        raise RuntimeError("refusing to drop streaming_knowledge; set STREAMING_MIGRATION_DOWN=1")
    from psycopg import connect

    from kp.infrastructure.session_memory import psycopg_dsn

    sql = (_MIGRATIONS / "001_streaming_knowledge_down.sql").read_text(encoding="utf-8")
    with connect(psycopg_dsn(dsn), autocommit=True) as conn:
        conn.execute(sql)


def _lock_head(conn, doc_id: str) -> DocumentHead | None:
    row = conn.execute(
        "SELECT * FROM streaming_knowledge.document_heads WHERE doc_id = %s FOR UPDATE",
        (doc_id,),
    ).fetchone()
    return None if row is None else _map_head(row)


def _write_head_and_event(conn, head: DocumentHead, event: dict[str, Any]) -> None:
    from psycopg.types.json import Jsonb

    conn.execute(
        """
        INSERT INTO streaming_knowledge.document_heads (
            doc_id, version, classification, allowed_roles, content_hash, status, title, corpus, body
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (doc_id) DO UPDATE SET
            version = EXCLUDED.version,
            classification = EXCLUDED.classification,
            allowed_roles = EXCLUDED.allowed_roles,
            content_hash = EXCLUDED.content_hash,
            status = EXCLUDED.status,
            title = EXCLUDED.title,
            corpus = EXCLUDED.corpus,
            body = EXCLUDED.body,
            updated_at = now()
        """,
        (
            head.doc_id,
            head.version,
            head.classification,
            Jsonb(list(head.allowed_roles)),
            head.content_hash,
            head.status,
            head.title,
            head.corpus,
            head.text,
        ),
    )
    conn.execute(
        """
        INSERT INTO streaming_knowledge.outbox (
            event_id, event_type, schema_version, doc_id, doc_version, payload
        ) VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            UUID(event["event_id"]),
            event["event_type"],
            event["schema_version"],
            event["doc_id"],
            event["version"],
            Jsonb(event),
        ),
    )


def _map_head(row: dict[str, Any]) -> DocumentHead:
    roles = row["allowed_roles"] or []
    return DocumentHead(
        doc_id=row["doc_id"],
        version=int(row["version"]),
        classification=row["classification"],
        allowed_roles=tuple(roles),
        content_hash=row["content_hash"],
        status=row["status"],
        title=row["title"],
        corpus=row["corpus"],
        text=row["body"],
    )
