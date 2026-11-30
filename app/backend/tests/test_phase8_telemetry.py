"""Interop spans and metrics stay on the allowlist and omit canaries."""

from __future__ import annotations

import json

import pytest

from kp.observability.agent_attrs import TelemetryAttributeError, sanitize_attrs
from kp.observability.metrics import INTEROP_LATENCY
from kp.observability.spans import span
from kp.observability.testing import install_memory_tracer, reset_memory_tracer, span_attr_maps

CANARY = "CANARY-SECRET-REBATE-991"
TOKEN = "canary-token-do-not-log"


def test_interop_attributes_are_bounded():
    with pytest.raises(TelemetryAttributeError):
        sanitize_attrs({"protocol": "mcp", "query": CANARY})
    with pytest.raises(TelemetryAttributeError):
        sanitize_attrs({"protocol": "stdio", "operation": "call_tool"})
    allowed = sanitize_attrs(
        {
            "protocol": "a2a",
            "operation": "send_task",
            "service_id": "svc-langgraph-retail",
            "outcome": "denied",
            "duration_ms": 12,
        }
    )
    assert allowed["protocol"] == "a2a"
    assert set(INTEROP_LATENCY._labelnames) == {"protocol", "operation", "outcome"}


def test_interop_span_omits_canaries():
    exporter = install_memory_tracer()
    try:
        with span(
            "interop",
            protocol="mcp",
            operation="call_tool",
            service_id="svc-mcp-knowledge",
            role="compliance_officer",
        ) as current:
            current.set(outcome="denied", duration_ms=4, task_id="phase8-span")
        rendered = json.dumps(span_attr_maps(exporter))
    finally:
        reset_memory_tracer()
    assert "protocol" in rendered
    assert CANARY not in rendered
    assert TOKEN not in rendered
    assert "phase8-span" in rendered
