"""Compare one local engineering lookup with the same lookup over MCP.

This is a local fixture measurement. It does not start a model and it is not a
capacity or production latency claim. Print p50, p95, sample count, and failures.
"""

from __future__ import annotations

import argparse
import time
from typing import Any

from kp.config import Settings
from kp.interop.lookup import execute_lookup, search_engineering
from kp.interop.mcp_client import lookup_via_mcp
from kp.security.rbac import Principal

_QUERY = "direct Gemini client"
_PRINCIPAL = Principal("bench", "compliance_officer")


def _percentile(samples: list[float], pct: float) -> float:
    if not samples:
        return 0.0
    ordered = sorted(samples)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    weight = rank - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def _local_once() -> None:
    result = execute_lookup(_PRINCIPAL, {"query": _QUERY, "limit": 1}, search_engineering, protocol="local")
    if result.get("outcome") != "evidence":
        raise RuntimeError(result.get("reason") or "local lookup failed")


def _remote_once(settings: Settings) -> None:
    result = lookup_via_mcp(_PRINCIPAL, _QUERY, settings)
    if result.get("outcome") != "evidence":
        raise RuntimeError(result.get("reason") or "mcp lookup failed")


def _time(fn: Any, samples: int) -> tuple[list[float], int]:
    durations: list[float] = []
    failures = 0
    for _ in range(samples):
        started = time.perf_counter()
        try:
            fn()
        except Exception:
            failures += 1
            continue
        durations.append((time.perf_counter() - started) * 1000)
    return durations, failures


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Local vs MCP lookup timings on synthetic fixtures")
    parser.add_argument("--samples", type=int, default=30)
    parser.add_argument("--mcp-url", required=True)
    parser.add_argument("--signing-key", required=True)
    args = parser.parse_args(argv)
    if args.samples < 5:
        raise SystemExit("samples must be at least 5")
    settings = Settings(
        mcp_knowledge_enabled=True,
        mcp_knowledge_url=args.mcp_url,
        interop_signing_key=args.signing_key,
        mcp_tool_timeout_seconds=5,
    )
    local, local_failures = _time(_local_once, args.samples)
    remote, remote_failures = _time(lambda: _remote_once(settings), args.samples)
    print(f"samples={args.samples} query={_QUERY!r} model=none corpus=engineering-fixtures")
    print(
        "local_ms "
        f"p50={_percentile(local, 0.50):.2f} p95={_percentile(local, 0.95):.2f} "
        f"ok={len(local)} failed={local_failures}"
    )
    print(
        "mcp_ms "
        f"p50={_percentile(remote, 0.50):.2f} p95={_percentile(remote, 0.95):.2f} "
        f"ok={len(remote)} failed={remote_failures}"
    )
    if local and remote:
        print(f"overhead_p50_ms={_percentile(remote, 0.50) - _percentile(local, 0.50):.2f}")
    if local_failures or remote_failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
