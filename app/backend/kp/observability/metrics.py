"""Prometheus counters/histograms scraped via /metrics (Grafana KP Overview)."""

from prometheus_client import Counter, Gauge, Histogram

# Latency is recorded in milliseconds (see application.audit / vision path).
_MS_BUCKETS = (5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 30000)

LLM_TOKENS = Counter("llm_tokens_total", "LLM tokens", ["direction"])
LLM_TOKENS_ATTRIBUTED = Counter(
    "llm_tokens_attributed_total",
    "LLM tokens with agent/team attribution",
    ["direction", "agent_id", "team", "gateway"],
)
RAG_LATENCY = Histogram("rag_latency_ms", "RAG pipeline latency ms", buckets=_MS_BUCKETS)
VISION_LATENCY = Histogram("vision_latency_ms", "Vision pipeline latency ms", buckets=_MS_BUCKETS)
CACHE_HIT_RATE = Gauge("semantic_cache_hit_rate", "Semantic cache hit rate")
CACHE_EVICTIONS = Counter("semantic_cache_evictions_total", "Cache entries dropped because a source document changed")
REQUESTS = Counter("kp_requests_total", "API requests", ["endpoint", "status"])
ACL_DENIES = Counter("acl_denies_total", "ACL denials", ["role"])
KILL_SWITCH_BLOCKS = Counter("agent_kill_switch_blocks_total", "Requests blocked by kill_switch_agents", ["agent_id"])

# Phase 7 agent-platform signals — labels are bounded enums only (no run/request IDs).
TOOL_OUTCOMES = Counter(
    "agent_tool_outcomes_total",
    "Agent tool boundary outcomes",
    ["agent_id", "tool_name", "outcome"],
)
GATEWAY_PROBES = Counter(
    "agent_gateway_probes_total",
    "Gateway probe results from the durable run worker",
    ["result"],
)
UNAUTHORIZED_BLOCKS = Counter(
    "agent_unauthorized_blocks_total",
    "Unauthorized action blocks at tool or admission boundaries",
    ["boundary", "reason"],
)
RUN_TERMINAL = Counter(
    "agent_run_terminal_total",
    "Accepted durable runs reaching a terminal status",
    ["status", "error_code"],
)
RUN_RESULT_LATENCY = Histogram(
    "agent_run_time_to_result_ms",
    "Wall time from accepted create to terminal status for durable runs",
    buckets=_MS_BUCKETS,
)
AGENT_OUTCOMES = Counter(
    "agent_invoke_outcomes_total",
    "Synchronous agent invoke outcomes",
    ["runtime", "outcome"],
)
# Labels are bounded enums. Task, run, and user ids must not be added here.
INTEROP_LATENCY = Histogram(
    "interop_operation_duration_ms",
    "Interop protocol operation latency in milliseconds",
    ["protocol", "operation", "outcome"],
    buckets=_MS_BUCKETS,
)
