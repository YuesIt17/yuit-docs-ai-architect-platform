# Design: Phase 7 telemetry and feedback loop

## Components

| Component | Responsibility |
| --- | --- |
| `kp.observability.agent_attrs` | Allowlisted span/metric attribute contract |
| Domain spans/metrics | Agent, tool, gateway, run-worker signals |
| `evals.feedback` | Capture → redact → review → promote CLI |
| Grafana + docs | SLI definitions, panels, runbook |
| Design docs | Durable audit and local measurement procedure |

## Telemetry contract

Allowlisted attributes only: correlation IDs (`request_id`, `run_id`), `agent_id`, `runtime`, `manifest_version`, `gateway_alias`, bounded `outcome` / `error_category` / `tool_outcome`, `retry_count`, `approval_status`, `attempt`, `event_type`, `mode`.

Forbidden on new spans/metrics: prompts, answers, documents, tokens/credentials, approval payloads, PII, unrestricted exception messages. Metric labels are bounded enums only — never request/run IDs.

## Async correlation

HTTP/chat spans remain the sync parent for in-request work. Durable run **worker** attempts do **not** resume the original HTTP span context (it is not stored in the ledger). Worker spans are new roots that set `run_id` and `event_type` so operators correlate via attributes / Tempo search. This is explicit link-by-id semantics, not W3C parent continuation.

## Feedback loop data flow

1. Capture an instrumented synthetic ADK or GraphRAG execution; mark `mode=MOCK` or `live`.
2. Redact exported spans into schema-versioned candidate JSON (allowlist reject-unknown).
3. Map expected inputs from approved fixture catalogs — never copy prompt text from raw spans.
4. Require an explicit review record before promotion; simulated reviews in tests are labeled.
5. Promote to `golden.jsonl` with stable case id + provenance; dedupe; reject unapproved/malformed.
6. CI runs `evals.run_eval` (deterministic only).

## Privacy threat model (summary)

| Threat | Control |
| --- | --- |
| Secret/PII in candidate export | Allowlist + canary negative tests |
| Prompt injection in fixture text | Reject unsafe patterns; fixture catalog only |
| Unreviewed contamination of CI set | Promotion requires `decision=approve` |
| High-cardinality metric explosion | Bounded label enums |

## Related ADRs

- [ADR-006](../../../architecture/adr/ADR-006-observability.md) — OTel/LGTM stack
- [ADR-015](../../../architecture/adr/ADR-015-durable-agent-runs-and-approval.md) — run ledger
- No new ADR unless promotion schema becomes a cross-cutting platform contract beyond this change
