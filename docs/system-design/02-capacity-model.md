# 02 — Capacity estimation and sizing model

**Status:** model + existing lab evidence, **not** production capacity proof. All new scenario inputs in this file are **ASSUMPTIONS** for design sensitivity, not platform usage statistics.

## Existing recorded measurements

| Workload | Profile | Sample | Observed |
| --- | --- | --- | --- |
| API + GraphRAG + ACL; MOCK LLM | Local uvicorn | 20 requests, concurrency 1 | ~79.5 RPS; p95 ~15.8 ms; success 20/20 |
| E2E /v1/chat; Ollama qwen2.5:0.5b | CPU-only lab | 10 requests, concurrency 1 | ~0.011 wall-clock RPS, success 5/10; p95 ~14.1s **successful requests only**; failures timed out |
| vLLM AWQ Qwen 1.5B GPU | Design profile | No GPU benchmark | **NOT VERIFIED** |
| Phase-6 Postgres run API latency | No completed end-to-end drill | None | **NOT MEASURED** |

Sources: [load report](../quality/load-report.md), [lab capacity](../quality/capacity-planning.md), [phase-6 evidence](../agent-platform/phase-6-evidence.md). **Do not extrapolate 79.5 RPS to LLM throughput.** At concurrency 1, a 20-request smoke is neither saturation nor p99 capacity.

## Workload variables

| Symbol | Definition | Unit |
| --- | --- | --- |
| U | Daily active users | users/day |
| q | Chat queries per active user each day | queries/user/day |
| a | Daily peak multiplier over evenly distributed traffic | dimensionless |
| s | Average agent/model service time under a defined load | seconds/request |
| p | Prompt tokens per chat including retrieved context | tokens/request |
| o | Generated output tokens per chat | tokens/request |
| r | Fraction of requests requiring model inference (cache misses after policy) | 0..1 |
| c | Concurrent agent runs | runs |
| d | New documents per day | docs/day |
| b | Average raw document size | bytes/doc |
| k | Chunks per document | chunks/doc |
| e | Embedding dimensions | elements/vector |

**Important:** a daily peak multiplier is only a planning shortcut. Real diurnal curves, bursts and tenant hot spots must be measured.

## Equations

- Average chat requests/s: `lambda_avg = U * q / 86400`.
- Assumed peak chat requests/s: `lambda_peak = lambda_avg * a`.
- Model request arrival rate: `lambda_model = lambda_peak * r`.
- Little's Law concurrency estimate at stable equilibrium: `L = lambda_model * W`, where `W` is **observed mean** residence time, not p95.
- Model input/output demand: `input_tokens/s = lambda_model * p`; `output_tokens/s = lambda_model * o` (do not add as equivalent compute).
- Raw document ingestion growth/day: `bytes_raw = d * b`, **before** replicas, indexes, lifecycle versions and backups.
- Vector payload lower bound (float32 only): `bytes_vectors = d * k * e * 4` per day, **before** graph/index metadata, HNSW, documents, replicas and snapshots.
- Total storage estimate: `raw + vector + index + WAL + checkpoints + logs + replicas + backups`, each counted by its actual retention and replication policy.
- For workflow execution distinguish `run throughput`, approval wait time, worker active time and **queueing delay**. Long human approval must not be booked as a worker CPU slot.

## Worked example — synthetic workload, NOT a forecast

ASSUME: `U=1000`, `q=4`, `a=8`, `r=1`, `p=2000`, `o=300`, `W=8 s` mean model request time. The 8 s is hypothetical and **not** inferred from the CPU lab p95.

| Derived quantity | Formula | Result |
| --- | --- | --- |
| Daily chats | 1000 × 4 | 4,000/day |
| Average arrival rate | 4000 / 86400 | 0.0463 requests/s |
| Synthetic peak | 0.0463 × 8 | 0.3704 requests/s |
| Input token rate at peak | 0.3704 × 2000 | ~741 input tokens/s |
| Output token rate at peak | 0.3704 × 300 | ~111 output tokens/s |
| Concurrent model requests (Little's Law) | 0.3704 × 8 | ~2.96 on average |

This is a **load envelope**, not a conclusion that a 3-sequence model server is sufficient; queueing, burstiness, admission caps, model-specific prefill/decode throughput, KV cache headroom and tail latency require benchmarking. The real CPU lab succeeded on only 5/10 requests, so it does not support this synthetic scenario.

ASSUME ingestion: `d=100`, `b=1 MiB`, `k=20`, `e=384`, float32.

- Raw objects: `100 MiB/day` (~35.6 GiB per 365 days without retention or compression).
- Embedding payload only: `100 * 20 * 384 * 4 = 3,072,000 bytes/day` (~1.05 GiB per 365 days); **index, metadata, Neo4j, snapshots and replication excluded**.

## GPU/model serving sizing — do not infer from parameter count alone

The existing [lab guide](../quality/capacity-planning.md) estimates ~2–3 GB for the Qwen2.5-1.5B AWQ vLLM design and recommends >=6 GB GPU, **without live GPU validation**. For real deployment compute layer/head-specific KV cache, scheduler overhead, concurrency, prompt length distribution, quantization compatibility, throughput and latency. Benchmark representative prefill vs decode workloads; measure resident VRAM and OOM/queue/timeout rates.

## Benchmark matrix to run before node sizing

| Dimension | Proposed variants | Record |
| --- | --- | --- |
| Chat load | 1, 2, 4, 8, 16 virtual users | achieved RPS, timeouts, p50/p95/p99, TTFT, tokens/s |
| Retrieval | ACL allow/deny; vector vs graph; cache on/off | query latency, recall, authorization outcomes |
| Workflow | worker count 1/2/4, lease expiry and approval wait | run completion time, duplicate effects, DB locks, queue age |
| Data | 1x/10x indexed KB with representative documents | Qdrant/Neo4j query and memory index size |
| Failure | unavailable model/DB/Flagd, injected worker crash | recovery time, fail-open violations, audit completeness |

**Rule:** no production capacity, cost, autoscaling or SLO claim without a workload definition, captured measurement, and failure/error distribution.
