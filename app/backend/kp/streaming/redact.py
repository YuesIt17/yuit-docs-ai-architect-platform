"""Quarantine records keep identifiers and hashes, not source text."""

from __future__ import annotations

from typing import Any

from kp.streaming.events import content_hash

_DROPPED = {"text", "prompt", "credential", "secret", "raw", "password", "token"}


def redact_event_payload(payload: Any) -> dict[str, Any]:
    """Return a quarantine body that cannot be used to recover sensitive text."""
    if not isinstance(payload, dict):
        return {"raw_omitted": True}
    kept: dict[str, Any] = {}
    for key, value in payload.items():
        if key in _DROPPED or key.endswith("_text") or key.endswith("_secret"):
            continue
        if isinstance(value, str) and len(value) > 500:
            continue
        kept[key] = value
    if "text" in payload:
        if "content_hash" not in kept:
            kept["content_hash"] = content_hash(str(payload.get("text") or ""))
        kept["text_omitted"] = True
    return kept
