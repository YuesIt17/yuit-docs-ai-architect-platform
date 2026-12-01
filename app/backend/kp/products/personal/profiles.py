"""Optional profile memory. Off unless the caller records explicit consent."""

from __future__ import annotations

from datetime import datetime, timedelta

from kp.products.errors import AccessDenied
from kp.security.rbac import Principal


class ProfileStore:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    def save(
        self,
        principal: Principal,
        profile_id: str,
        body: dict,
        *,
        consent: bool,
        ttl_seconds: int,
        now: datetime,
    ) -> None:
        if not consent:
            raise AccessDenied("consent required")
        if ttl_seconds < 1:
            raise AccessDenied("ttl required")
        self.rows[profile_id] = {
            "owner_user_id": principal.user_id,
            "body": dict(body),
            "expires_at": now + timedelta(seconds=ttl_seconds),
        }

    def export(self, principal: Principal, profile_id: str, now: datetime) -> dict | None:
        self.purge(now)
        row = self.rows.get(profile_id)
        if row is None:
            return None
        if row["owner_user_id"] != principal.user_id:
            raise AccessDenied()
        return dict(row["body"])

    def delete(self, principal: Principal, profile_id: str) -> bool:
        row = self.rows.get(profile_id)
        if row is None:
            return False
        if row["owner_user_id"] != principal.user_id:
            raise AccessDenied()
        del self.rows[profile_id]
        return True

    def purge(self, now: datetime) -> int:
        stale = [key for key, row in self.rows.items() if row["expires_at"] <= now]
        for key in stale:
            del self.rows[key]
        return len(stale)


PROFILE_STORE = ProfileStore()
