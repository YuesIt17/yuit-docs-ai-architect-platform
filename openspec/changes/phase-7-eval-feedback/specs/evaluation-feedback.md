# Spec: evaluation feedback and agent telemetry

## Requirements

- **MUST** emit allowlisted agent/tool/run span attributes on success and failure paths without prompts, documents, secrets, or raw exceptions.
- **MUST** keep metric labels bounded; **MUST NOT** put identifiers on metric labels.
- **MUST NOT** record missing token usage as zero on new telemetry paths that lack usage.
- **MUST** reject unknown fields and unsafe inputs when building review candidates.
- **MUST** require explicit human (or explicitly simulated) review before golden promotion.
- **MUST NOT** auto-label observed model responses as ground truth.
- **MUST** deduplicate promotions by stable case id; rejected/unreviewed candidates **MUST NOT** enter CI golden data.
- **MUST** preserve deterministic ACL/no-leak gates; optional judge **MUST NOT** override them.
- **SHOULD** expose PromQL panels for implemented agent SLIs and mark unavailable signals explicitly.

## Acceptance scenarios

1. In-memory exporter shows correlated attrs on success, tool deny, gateway failure, retry, and approval paths.
2. Secret/PII canaries never appear in candidates, new spans, or metric label sets.
3. Malformed, unapproved, rejected, duplicate, and unsupported-schema promotions fail closed.
4. Baseline `evals.run_eval` passes; deliberate golden regression fails nonzero; restore passes.
