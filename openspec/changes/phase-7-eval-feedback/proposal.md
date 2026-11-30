# Proposal: Phase 7 evaluation feedback loop and operational visibility

## Problem

Observability and CI evals exist, but agent/tool spans are incomplete, agent SLIs are unmeasured drafts, and there is no privacy-aware path from an instrumented run to a reviewed golden case and CI regression gate.

## User

Platform maintainers and portfolio reviewers who need reproducible evidence that failures are diagnosable and that unsafe outputs cannot quietly enter the eval dataset.

## Boundaries

- Extend existing OpenTelemetry + LGTM + `evals.run_eval`; do not add a second telemetry SDK, eval SaaS, or web review service.
- Preserve RetailPartnerX GraphRAG, ADK reviewer, and the Phase 6 run ledger.
- Raw traces stay local/gitignored; only allowlisted sanitized candidates may be reviewed and promoted.

## Non-goals

MCP/A2A/AG-UI, Temporal, MLflow, Datadog, general HITL product, long-term memory, production certification, speculative SLO claims, cloud egress for judges.

## Alternatives considered

| Option | Why not |
| --- | --- |
| Export raw Tempo traces into golden.jsonl | Privacy and schema risk |
| Auto-label model answers as ground truth | Contaminates the regression set |
| New audit database | Out of scope; design only on the existing ledger |

## Acceptance (summary)

AC01–AC09 in the Phase 7 brief: compatible baselines, in-memory telemetry tests, sanitized promote path with negatives, eval regression proof, dashboards/runbook, ACL gates mandatory, audit/measurement docs without unsupported claims, docs/presentation aligned with evidence.
