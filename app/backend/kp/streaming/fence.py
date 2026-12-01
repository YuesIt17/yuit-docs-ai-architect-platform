"""Version and ACL fence. A streaming hit is denied unless every check passes."""

from __future__ import annotations

import hashlib

from kp.security.rbac import Principal, can_access
from kp.streaming.store import DocumentHead


def authorize_streaming_read(
    head: DocumentHead | None,
    projection_version: int | None,
    principal: Principal,
) -> bool:
    """Return true only for a published head whose projection version matches and whose ACL allows the caller."""
    if head is None or head.status != "published":
        return False
    if projection_version is None or int(projection_version) != int(head.version):
        return False
    return can_access(principal, head.classification, head.allowed_roles)


def streaming_cache_key(
    *,
    knowledge_version: int,
    model: str,
    prompt_version: str,
    role: str,
    doc_id: str,
) -> str:
    raw = f"{knowledge_version}|{model}|{prompt_version}|{role}|{doc_id}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class VersionedCache:
    """Cache entries carry the knowledge version. A revoke misses even if deletion of the old key lags."""

    def __init__(self) -> None:
        self._items: dict[str, dict] = {}

    def get(self, key: str, *, head: DocumentHead | None):
        item = self._items.get(key)
        if item is None or head is None:
            return None
        if head.status != "published" or int(head.version) != int(item["version"]):
            return None
        return item["value"]

    def put(self, key: str, value: str, *, head: DocumentHead) -> None:
        self._items[key] = {"value": value, "version": head.version}
