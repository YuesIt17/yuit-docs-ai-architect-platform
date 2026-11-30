"""Synthetic supplier-policy fixtures. Fictional, with an explicit restricted document."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from kp.security.rbac import Principal, can_access

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "supplier"


@dataclass(frozen=True)
class SupplierDocument:
    doc_id: str
    chunk_id: str
    title: str
    classification: str
    allowed_roles: tuple[str, ...]
    keywords: tuple[str, ...]
    rule: str
    text: str


@lru_cache(maxsize=1)
def load_supplier_corpus() -> tuple[SupplierDocument, ...]:
    documents: list[SupplierDocument] = []
    for path in sorted(FIXTURES.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        documents.append(
            SupplierDocument(
                doc_id=str(raw["doc_id"]),
                chunk_id=str(raw["chunk_id"]),
                title=str(raw["title"]),
                classification=str(raw["classification"]),
                allowed_roles=tuple(raw["allowed_roles"]),
                keywords=tuple(str(item).casefold() for item in raw["keywords"]),
                rule=str(raw["rule"]),
                text=str(raw["text"]),
            )
        )
    return tuple(documents)


def search_supplier(query: str, principal: Principal, *, limit: int) -> tuple[list[SupplierDocument], int]:
    """Match keywords. Role comes from the principal, never from the query."""
    haystack = (query or "").casefold()
    visible: list[SupplierDocument] = []
    withheld = 0
    for document in load_supplier_corpus():
        if not any(keyword in haystack for keyword in document.keywords):
            continue
        if can_access(principal, document.classification, document.allowed_roles):
            if len(visible) < limit:
                visible.append(document)
        else:
            withheld += 1
    return visible, withheld
