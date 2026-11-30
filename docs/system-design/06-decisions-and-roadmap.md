# 06 — Architecture decisions, trade-offs and staged evolution

**Status:** synthesis of existing documented decisions plus proposed sequencing. Nothing here supersedes the canonical ADRs.

## Decision register

| Decision | Existing position | Trade-off / revisit trigger |
| --- | --- | --- |
| Local model perimeter | Default MOCK / Ollama; vLLM GPU profile design | Security and reproducibility vs throughput; reassess only with measured workload |
| LangGraph Retail GraphRAG | Preserve the working reference | Avoid migration risk; new runtime chosen per agent |
| Google ADK | One in-process read-only reviewer, MOCK tested | Separate deployment only after live verified tool calling |
| LiteLLM | Optional routing via gateway | Central control/metering vs new availability dependency; prove live Ollama and outages |
| Feature flags | Admission and selected action checks | Fail closed for unsafe writes; active-run cancellation not guaranteed |
| PostgreSQL run ledger | Single simulated acknowledgement; leases/fencing/local transaction | Simpler than Temporal for one case; remote effects require a new design |
| A2A | Future cross-service interoperability | New distributed failure modes and identity delegation; don't use for internal function calls |
| Multi-domain expansion | Future domain modules | Data-purpose boundaries and evaluation first; no healthcare claims |

Canonical ADRs: [ADR directory](../../architecture/adr/) and [agent-platform design](../agent-platform/README.md).

## Proposed next increments

1. **Evidence reconciliation:** align phase-6 design with the current backend migration, routes, worker and tests; add explicit proof for each edge.
2. **Recovery closure:** finish Compose Postgres API/worker restart drill (previously incomplete), record raw logs and outcome.
3. **Capacity closure:** benchmark E2E local model, ACL retrieval, run worker and optional gateway at fixed concurrency; update capacity with measurements and cost envelope.
4. **Security hardening:** capture egress, enforce credential/tool/tenant scoping; establish durable audit and retention requirements.
5. **Runtime adapters:** verify real ADK tool calling before introducing an independently deployed service.
6. **Interoperability:** implement one narrow A2A read-only case only after identity and authorization are demonstrated.

## Architecture review template

Every significant change should answer:

- **Decision:** what changes, which alternatives were considered, why now?
- **Architecture driver:** functionality, constraints and measurable quality attributes.
- **Boundaries:** tenant, identity, data sensitivity, network/egress, model and tool authority.
- **Consistency:** who owns state; retry, ordering, idempotency and recovery guarantees.
- **Capacity:** equations + input provenance + traffic/test profile + cost sensitivity.
- **Failure mode:** timeout, partial success, re-delivery, provider and DB outage.
- **Evidence:** source commit, test command, raw result, negative test, open gaps.
- **Rollout:** compatibility/migration, rollback, feature flag and observation window.

Do not promote speculative roadmap components to implemented status merely because a diagram includes them.
