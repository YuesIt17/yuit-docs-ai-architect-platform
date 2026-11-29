"""Synthetic engineering-policy corpus. Documents are fictional and read from disk."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from kp.security.rbac import Principal, can_access

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@dataclass(frozen=True)
class PolicyDocument:
    doc_id: str
    chunk_id: str
    title: str
    classification: str
    allowed_roles: tuple[str, ...]
    keywords: tuple[str, ...]
    rule: str
    text: str


@dataclass(frozen=True)
class PolicyMatch:
    document: PolicyDocument
    withheld: bool


@lru_cache(maxsize=1)
def load_corpus() -> tuple[PolicyDocument, ...]:
    documents: list[PolicyDocument] = []
    for path in sorted(FIXTURES.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        documents.append(
            PolicyDocument(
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


def search_policy(query: str, principal: Principal) -> tuple[list[PolicyDocument], int]:
    """Return accessible matches and a count of matches withheld by clearance.

    The query is matched against keywords. Role and classification are taken
    from the caller, never from the query text.
    """
    haystack = (query or "").casefold()
    visible: list[PolicyDocument] = []
    withheld = 0
    for document in load_corpus():
        if not any(keyword in haystack for keyword in document.keywords):
            continue
        if can_access(principal, document.classification, document.allowed_roles):
            visible.append(document)
        else:
            withheld += 1
    return visible, withheld
