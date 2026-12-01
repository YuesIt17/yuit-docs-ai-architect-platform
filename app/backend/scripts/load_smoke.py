"""Parameterized load smoke (not a capacity test). Writes raw JSON under docs/load-testing/load/.

Optionally refreshes a markdown fragment; the curated docs/quality/load-report.md is maintained by hand.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import platform
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[3]
QUESTIONS = [
    "What allergens are in FreshFarm oats?",
    "What does the policy say about gluten and nuts?",
    "Tell me about FarmSoft cottage cheese",
    "What are the labeling requirements for milk?",
    "Shelf labeling policy allergens",
]


def percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(p * (len(sorted_vals) - 1))))
    return sorted_vals[idx]


def run_streaming_samples(count: int = 50) -> dict:
    """In-process head, outbox, and fenced read. No broker and no model call."""
    backend = Path(__file__).resolve().parents[1]
    if str(backend) not in sys.path:
        sys.path.insert(0, str(backend))
    from kp.domain.nodes import DocumentNode
    from kp.interop.supplier_corpus import load_supplier_corpus
    from kp.security.rbac import Principal
    from kp.streaming.bounds import Bounds
    from kp.streaming.pipeline import KnowledgeStream

    source = next(item for item in load_supplier_corpus() if item.doc_id == "sup-pol-002")
    principal = Principal("svc-adk-reviewer", "category_manager")
    stream = KnowledgeStream(
        bounds=Bounds(batch_size=max(count, 1), max_batches=4, time_budget_s=30, max_concurrency=1)
    )
    latencies: list[float] = []
    error_names: list[str] = []
    wall_started = time.perf_counter()
    for index in range(count):
        started = time.perf_counter()
        doc_id = f"sup-pol-smoke-{index}"
        try:
            stream.publish_document(
                DocumentNode(
                    doc_id=doc_id,
                    title=source.title,
                    corpus="supplier-policy",
                    classification=source.classification,
                    allowed_roles=list(source.allowed_roles),
                    text=source.text,
                ),
                supplier_id=f"supplier-smoke-{index}",
            )
            stream.drain()
            if stream.read(doc_id, principal) is None:
                error_names.append("denied")
        except Exception as exc:
            error_names.append(type(exc).__name__)
        latencies.append((time.perf_counter() - started) * 1000)
    elapsed_s = time.perf_counter() - wall_started
    sample_errors = len(error_names)
    recovery_stream = KnowledgeStream(
        bounds=Bounds(batch_size=4, max_batches=2, time_budget_s=5, max_concurrency=1)
    )
    recovery_stream.publish_document(
        DocumentNode(
            doc_id="sup-pol-smoke-recovery",
            title=source.title,
            corpus="supplier-policy",
            classification=source.classification,
            allowed_roles=list(source.allowed_roles),
            text=source.text,
        ),
        supplier_id="supplier-smoke-recovery",
    )
    stopped = recovery_stream.read("sup-pol-smoke-recovery", principal) is None
    recovery_started = time.perf_counter()
    recovery_stream.drain()
    recovered = recovery_stream.read("sup-pol-smoke-recovery", principal) is not None
    recovery_ms = (time.perf_counter() - recovery_started) * 1000
    if not recovered:
        error_names.append("recovery_denied")
    lat = sorted(latencies)
    uname = platform.uname()
    return {
        "samples": count,
        "concurrency": 1,
        "errors": sample_errors,
        "error_names": error_names,
        "success_rate": (count - sample_errors) / count if count else 0.0,
        "elapsed_s": elapsed_s,
        "throughput_per_s": (count / elapsed_s) if elapsed_s else 0.0,
        "lag_ms": {
            "p50": percentile(lat, 0.50),
            "p95": percentile(lat, 0.95),
            "p99": percentile(lat, 0.99),
            "avg": statistics.mean(lat) if lat else 0.0,
            "max": max(lat) if lat else 0.0,
        },
        "stopped_consumer_unread": stopped,
        "recovery_ms": recovery_ms,
        "recovered": recovered,
        "topology": "in-process memory bus, one consumer, concurrency 1",
        "model": "MOCK path; no local model and no broker",
        "hardware": {
            "system": uname.system,
            "release": uname.release,
            "machine": uname.machine,
            "processor": uname.processor,
        },
    }


def _write_streaming(args: argparse.Namespace) -> None:
    measured = run_streaming_samples(args.count)
    meta = {
        "generated_at": datetime.now(UTC).isoformat(),
        "scenario": "streaming",
        "count": args.count,
        "concurrency": 1,
        "note": "in-process smoke only — not a broker delay and not a capacity test",
        "success_rate": measured["success_rate"],
        "error_rate": (measured["errors"] / args.count) if args.count else 0.0,
        "rps_approx": measured["throughput_per_s"],
        "latency_ms": measured["lag_ms"],
        "streaming": measured,
    }
    raw_dir = ROOT / "docs" / "load-testing" / "load"
    raw_dir.mkdir(parents=True, exist_ok=True)
    tag = (args.label or "streaming").strip().replace(" ", "_")
    raw_path = raw_dir / f"smoke_{tag}_{args.count}x1.json"
    raw_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("scenario", "rps_approx", "success_rate", "latency_ms")}, indent=2))
    print(f"wrote {raw_path}")


async def run_once(client: httpx.AsyncClient, base: str, token: str, message: str) -> dict:
    t0 = time.perf_counter()
    err = None
    status = 0
    try:
        r = await client.post(
            f"{base}/v1/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": message, "stream": False},
        )
        status = r.status_code
        r.raise_for_status()
        body = r.json()
        acl = body.get("acl_decision")
        provider = body.get("llm_provider")
    except Exception as exc:
        err = f"{exc.__class__.__name__}: {exc}"
        acl = None
        provider = None
    ms = (time.perf_counter() - t0) * 1000
    return {
        "latency_ms": ms,
        "ok": err is None,
        "status": status,
        "error": err,
        "acl_decision": acl,
        "llm_provider": provider,
        "message": message,
    }


async def main() -> None:
    p = argparse.ArgumentParser(description="KP load smoke (sequential or lightly concurrent)")
    p.add_argument("--base-url", default="http://127.0.0.1:8080")
    p.add_argument("--token", default="manager")
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--concurrency", type=int, default=1)
    p.add_argument(
        "--scenario",
        choices=["cache_miss", "cache_hit", "mixed", "streaming"],
        default="cache_miss",
        help="cache_hit reuses one question; cache_miss rotates questions; streaming is in-process",
    )
    p.add_argument("--seed", type=int, default=42)
    p.add_argument(
        "--label",
        default="",
        help="Filename tag (e.g. mock, ollama); default = scenario name",
    )
    p.add_argument(
        "--write-report-fragment",
        action="store_true",
        help="Also write docs/load-testing/load/last_run.md (does not overwrite load-report.md)",
    )
    p.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        help="HTTP timeout seconds (raise for Ollama on CPU)",
    )
    args = p.parse_args()
    if args.scenario == "streaming":
        _write_streaming(args)
        return

    results: list[dict] = []
    async with httpx.AsyncClient(timeout=args.timeout, trust_env=False) as client:
        health = await client.get(f"{args.base_url}/health")
        health.raise_for_status()
        health_json = health.json()
        # warmup
        await run_once(client, args.base_url, args.token, QUESTIONS[0])

        sem = asyncio.Semaphore(max(1, args.concurrency))

        async def bounded(i: int) -> dict:
            async with sem:
                if args.scenario == "cache_hit":
                    msg = QUESTIONS[0]
                else:
                    msg = QUESTIONS[i % len(QUESTIONS)]
                return await run_once(client, args.base_url, args.token, msg)

        results = await asyncio.gather(*[bounded(i) for i in range(args.count)])

    ok = [r for r in results if r["ok"]]
    lat = sorted(r["latency_ms"] for r in ok)
    elapsed_s = sum(r["latency_ms"] for r in results) / 1000.0
    rps = (len(results) / elapsed_s) if elapsed_s else 0.0
    success_rate = len(ok) / len(results) if results else 0.0

    meta = {
        "generated_at": datetime.now(UTC).isoformat(),
        "base_url": args.base_url,
        "scenario": args.scenario,
        "count": args.count,
        "concurrency": args.concurrency,
        "seed": args.seed,
        "note": "smoke only — not a capacity / scaling limit test",
        "health": health_json,
        "success_rate": success_rate,
        "error_rate": 1.0 - success_rate,
        "rps_approx": rps,
        "latency_ms": {
            "p50": percentile(lat, 0.50),
            "p95": percentile(lat, 0.95),
            "p99": percentile(lat, 0.99),
            "avg": statistics.mean(lat) if lat else 0.0,
            "max": max(lat) if lat else 0.0,
        },
        "results": results,
    }

    raw_dir = ROOT / "docs" / "load-testing" / "load"
    raw_dir.mkdir(parents=True, exist_ok=True)
    tag = (args.label or args.scenario).strip().replace(" ", "_")
    provider = health_json.get("llm_provider", "unknown")
    raw_path = raw_dir / f"smoke_{tag}_{args.count}x{args.concurrency}.json"
    raw_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.write_report_fragment:
        frag = raw_dir / "last_run.md"
        frag.write_text(
            "# Last load_smoke run\n\n"
            f"| Field | Value |\n|-------|-------|\n"
            f"| Generated | {meta['generated_at']} |\n"
            f"| Label | `{tag}` |\n"
            f"| Scenario | `{args.scenario}` |\n"
            f"| Base URL | `{args.base_url}` |\n"
            f"| Count / concurrency | {args.count} / {args.concurrency} |\n"
            f"| Success rate | {success_rate:.2%} |\n"
            f"| RPS (approx) | {rps:.2f} |\n"
            f"| Latency p50 / p95 / p99 ms | "
            f"{meta['latency_ms']['p50']:.1f} / {meta['latency_ms']['p95']:.1f} / {meta['latency_ms']['p99']:.1f} |\n"
            f"| Effective LLM (from /health) | `{provider}` |\n"
            f"| Store backend | `{health_json.get('store_backend')}` |\n"
            f"| Raw | `{raw_path.relative_to(ROOT).as_posix()}` |\n",
            encoding="utf-8",
        )
        print(f"wrote {frag}")

    print(json.dumps({k: meta[k] for k in ("scenario", "rps_approx", "success_rate", "latency_ms")}, indent=2))
    print(f"wrote {raw_path}")


if __name__ == "__main__":
    asyncio.run(main())
