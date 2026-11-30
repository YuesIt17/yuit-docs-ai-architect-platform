"""Named domain spans for GraphRAG, ADK, and run-worker paths (OBS-01 / Phase 7)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from kp.observability.agent_attrs import apply_span_attributes, sanitize_attrs

_TRACER_NAME = "kp.domain"
_test_tracer: Any | None = None


class DomainSpan:
    """Thin handle so callers can set allowlisted attributes after work finishes."""

    def __init__(self, span: Any | None = None):
        self._span = span

    def set(self, **attrs: Any) -> None:
        if self._span is None:
            sanitize_attrs(attrs)  # still validate
            return
        apply_span_attributes(self._span, attrs)


def set_test_tracer(tracer: Any | None) -> None:
    """Tests install an in-memory tracer without fighting the global provider lock."""
    global _test_tracer
    _test_tracer = tracer


def get_tracer():
    if _test_tracer is not None:
        return _test_tracer
    try:
        from opentelemetry import trace

        return trace.get_tracer(_TRACER_NAME)
    except Exception:
        return None


@contextmanager
def span(name: str, **attrs: Any) -> Iterator[DomainSpan]:
    """Start a domain span; no-op if OTel is not configured. Yields a DomainSpan handle."""
    tracer = get_tracer()
    if tracer is None:
        sanitize_attrs(attrs)
        yield DomainSpan()
        return
    with tracer.start_as_current_span(name) as sp:
        apply_span_attributes(sp, attrs)
        handle = DomainSpan(sp)
        yield handle


def current_trace_id() -> str | None:
    try:
        from opentelemetry import trace

        ctx = trace.get_current_span().get_span_context()
        if not ctx or not ctx.is_valid:
            return None
        return format(ctx.trace_id, "032x")
    except Exception:
        return None
