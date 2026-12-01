"""HTTP client. Credentials come from the caller and are not written to errors."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import httpx

_RETRY_STATUSES = {502, 503, 504}


class CoraiumError(RuntimeError):
    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = _redact(detail)
        super().__init__(f"HTTP {status}: {self.detail}")


def _redact(text: str) -> str:
    lowered = text.lower()
    if "bearer " in lowered or "authorization" in lowered:
        return "redacted"
    return text[:500]


class CoraiumClient:
    """Discover and invoke registered agents. Streaming resume is a new invoke.

    The platform does not keep a stream cursor. `reconnect` starts a new request.
    """

    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        timeout: float = 5.0,
        client: httpx.Client | None = None,
    ):
        self._token = token
        self._owns = client is None
        headers = {"Authorization": f"Bearer {token}"}
        self._client = client or httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout, headers=headers)

    def close(self) -> None:
        if self._owns:
            self._client.close()

    def __enter__(self) -> CoraiumClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def list_agents(self) -> list[dict[str, Any]]:
        return self._json("GET", "/v1/agents")

    def invoke(self, agent_id: str, message: str, *, session_id: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"message": message, "stream": False}
        if session_id:
            body["session_id"] = session_id
        return self._json("POST", f"/v1/agents/{agent_id}/invoke", json=body)

    def create_run(
        self,
        *,
        agent_id: str,
        action_kind: str,
        policy_query: str,
        idempotency_key: str,
    ) -> tuple[int, dict[str, Any]]:
        response = self._send(
            "POST",
            "/v1/agent-runs",
            json={
                "agent_id": agent_id,
                "action_kind": action_kind,
                "policy_query": policy_query,
            },
            headers={"Idempotency-Key": idempotency_key},
            retry=True,
        )
        return response.status_code, response.json()

    def get_run(self, run_id: str) -> dict[str, Any]:
        return self._json("GET", f"/v1/agent-runs/{run_id}")

    def cancel_run(self, run_id: str, *, expected_version: int, action_digest: str | None = None) -> dict[str, Any]:
        return self._json(
            "POST",
            f"/v1/agent-runs/{run_id}/cancel",
            json={"expected_version": expected_version, "action_digest": action_digest},
        )

    def iter_events(self, agent_id: str, message: str) -> Iterator[tuple[str, dict[str, Any]]]:
        response = self._send(
            "POST",
            f"/v1/agents/{agent_id}/invoke",
            json={"message": message, "stream": True},
            retry=False,
        )
        if response.status_code >= 400:
            raise CoraiumError(response.status_code, response.text)
        yield from _parse_sse(response.iter_text())

    def reconnect(self, agent_id: str, message: str) -> dict[str, Any]:
        """Start a new invoke. This does not resume a dropped token stream."""
        return self.invoke(agent_id, message)

    def _json(self, method: str, path: str, **kwargs: Any) -> Any:
        response = self._send(method, path, **kwargs)
        if response.status_code >= 400:
            raise CoraiumError(response.status_code, response.text)
        return response.json()

    def _send(self, method: str, path: str, *, retry: bool | None = None, **kwargs: Any) -> httpx.Response:
        idempotent = method in {"GET", "HEAD"} or "Idempotency-Key" in (kwargs.get("headers") or {})
        allow_retry = idempotent if retry is None else retry
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise CoraiumError(504, "timeout") from exc
        if allow_retry and response.status_code in _RETRY_STATUSES:
            response = self._client.request(method, path, **kwargs)
        return response


def _parse_sse(chunks: Iterator[str]) -> Iterator[tuple[str, dict[str, Any]]]:
    buffer = ""
    event = "message"
    for chunk in chunks:
        buffer += chunk
        while "\n\n" in buffer:
            block, buffer = buffer.split("\n\n", 1)
            data = ""
            event = "message"
            for line in block.splitlines():
                if line.startswith("event:"):
                    event = line.split(":", 1)[1].strip()
                elif line.startswith("data:"):
                    data += line.split(":", 1)[1].strip()
            if data:
                yield event, json.loads(data)
    if buffer.strip():
        raise CoraiumError(500, "incomplete event stream")
