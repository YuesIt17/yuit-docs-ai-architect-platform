"""In-memory OTel helpers for Phase 7 telemetry tests."""

from __future__ import annotations

from typing import Any

from kp.observability.spans import set_test_tracer


def install_memory_tracer():
    """Install a process-local in-memory tracer used by `kp.observability.spans`."""
    import os

    # CI sets OTEL_SDK_DISABLED=true, which forces NoOpTracer even from a local provider.
    os.environ.pop("OTEL_SDK_DISABLED", None)

    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    set_test_tracer(provider.get_tracer("kp.domain"))
    return exporter


def reset_memory_tracer() -> None:
    import os

    set_test_tracer(None)
    # Restore the CI default so non-telemetry tests stay quiet.
    os.environ.setdefault("OTEL_SDK_DISABLED", "true")


def span_attr_maps(exporter) -> list[dict[str, Any]]:
    """Flatten finished spans to name + attribute dicts."""
    out = []
    for item in exporter.get_finished_spans():
        out.append(
            {
                "name": item.name,
                "attrs": {k: v for k, v in (item.attributes or {}).items()},
            }
        )
    return out
