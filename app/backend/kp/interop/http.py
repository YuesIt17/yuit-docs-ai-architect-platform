"""HTTP helpers for the interop services. Trace context is not an authorization input."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from starlette.responses import JSONResponse

_TRACEPARENT = re.compile(r"^[0-9a-f]{2}-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}$")
_REQUEST_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")


def health_body(service_id: str) -> dict[str, Any]:
    return {"status": "ok", "service_id": service_id, "ready": True}


def health_response(service_id: str) -> JSONResponse:
    return JSONResponse(health_body(service_id))


def header_map(scope: Mapping[str, Any]) -> dict[str, str]:
    found: dict[str, str] = {}
    for key, value in scope.get("headers") or []:
        found[key.decode("latin-1").lower()] = value.decode("latin-1")
    return found


def trace_id_from(headers: Mapping[str, str]) -> str | None:
    match = _TRACEPARENT.fullmatch((headers.get("traceparent") or "").strip().lower())
    if match is None:
        return None
    return match.group(1)


def request_id_from(headers: Mapping[str, str]) -> str | None:
    value = (headers.get("x-request-id") or "").strip()
    if _REQUEST_ID.fullmatch(value) is None:
        return None
    return value


def json_bytes(payload: dict[str, Any], status: int = 200) -> tuple[int, bytes]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return status, body


def unauthorized_body(reason: str) -> dict[str, str]:
    return {"error": "unauthorized", "reason": reason}
