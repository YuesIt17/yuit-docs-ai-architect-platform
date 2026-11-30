"""Independent ADK process for the supplier-policy reviewer.

This is not a second public agent API. Callers of the platform still use
`/v1/agents/{id}/invoke`. The process exists so the reviewer can run apart
from the LangGraph A2A service.
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from kp.agents.registry import AgentRegistry, default_manifests_dir
from kp.agents.runtime import AdkRuntime, RuntimeTurn
from kp.config import get_settings
from kp.infrastructure.llm import LLMClient
from kp.interop import AUD_ADK, SERVICE_ADK
from kp.interop.delegation import DelegationError, bearer_token, verify_delegation
from kp.interop.http import request_id_from, trace_id_from

_ALLOWED_BODY = frozenset({"message", "request_id"})


def build_app() -> Starlette:
    return Starlette(
        routes=[
            Route("/health", endpoint=_health_route, methods=["GET"]),
            Route("/ready", endpoint=_health_route, methods=["GET"]),
            Route("/internal/supplier-review", endpoint=_review, methods=["POST"]),
        ]
    )


def _health() -> dict[str, Any]:
    return {"status": "ok", "service_id": SERVICE_ADK, "ready": True}


def _health_route(_request: Request) -> JSONResponse:
    return JSONResponse(_health())


async def _review(request: Request) -> JSONResponse:
    raw = await request.body()
    if len(raw) > 8000:
        return JSONResponse({"error": "malformed", "reason": "too_large"}, status_code=400)
    try:
        body = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JSONResponse({"error": "malformed", "reason": "malformed"}, status_code=400)
    if not isinstance(body, dict) or not set(body) <= _ALLOWED_BODY:
        return JSONResponse({"error": "malformed", "reason": "forbidden_argument"}, status_code=400)
    message = body.get("message")
    if not isinstance(message, str) or not message.strip() or len(message) > 400:
        return JSONResponse({"error": "malformed", "reason": "malformed"}, status_code=400)
    try:
        token = bearer_token(request.headers.get("authorization"))
        delegation = verify_delegation(
            token,
            audience=AUD_ADK,
            key=os.environ.get("INTEROP_SIGNING_KEY", ""),
            consume=True,
        )
    except DelegationError as exc:
        return JSONResponse({"error": "unauthorized", "reason": exc.reason}, status_code=401)
    settings = get_settings()
    registry = AgentRegistry()
    registry.load_dir(default_manifests_dir())
    manifest = registry.require("supplier-policy-evidence-reviewer")
    request_id = request_id_from({"x-request-id": str(body.get("request_id") or "")}) or "adk-review"
    turn = RuntimeTurn(
        manifest=manifest,
        request_id=request_id,
        session_id=request_id,
        message=message,
        principal=delegation.principal(),
        model_alias=manifest.spec.model.alias,
        thread_id=None,
        agent=None,
        llm=LLMClient(settings),
    )
    state = await AdkRuntime().invoke(turn)
    payload = {
        "service_id": SERVICE_ADK,
        "answer": state.get("answer"),
        "citations": state.get("citations") or [],
        "acl_decision": state.get("acl_decision"),
        "degraded": bool(state.get("degraded")),
        "trace_id": trace_id_from({key.lower(): value for key, value in request.headers.items()}),
    }
    return JSONResponse(payload)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ADK supplier-policy reviewer service")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8093)
    args = parser.parse_args(argv)
    key = os.environ.get("INTEROP_SIGNING_KEY", "")
    if len(key) < 16 or "canary-token-do-not-log" in key.casefold():
        raise SystemExit("INTEROP_SIGNING_KEY must be set to at least 16 characters")
    os.environ.setdefault("OTEL_SERVICE_NAME", "kp-adk-reviewer")
    get_settings.cache_clear()
    import uvicorn

    uvicorn.run(build_app(), host=args.host, port=args.port, log_level="warning", access_log=False)


if __name__ == "__main__":
    main()
