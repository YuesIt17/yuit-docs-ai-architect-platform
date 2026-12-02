# Coraium Agent Platform — documentation

Architecture, control-plane, engineering standards, public diagrams and launch planning. **RetailPartnerX** is the working LangGraph retail example. One read-only Google ADK engineering reviewer is unit-tested. Phase 8 adds a synthetic supplier-policy reviewer, a Streamable HTTP MCP lookup, and one A2A 1.0 JSON-RPC delegation between separate processes (MOCK model; live tool-calling not verified). Phase 9 adds an optional streaming head and outbox (default off, single-node, not HA). Phase 10 keeps one supplier-policy version on that consumer and does not add Debezium, Apicurio, or Flink. Phase 11 opens one MOCK read-only review on the in-memory bus. Phase 12 keeps the broker on one KRaft node. A later recheck measured one idle restore and did not claim an RTO. Phases 13–16 add synthetic enterprise, engineering, and personal products on the same registry. They are not a production release. See [productization-evidence.md](./productization-evidence.md).

| Doc | Purpose |
| --- | ------- |
| [brand-assets/coraium-agent-platform.svg](brand-assets/coraium-agent-platform.svg) | Coraium Agent Platform logo for README / repository branding |
| [public-architecture.md](public-architecture.md) | Mermaid views: platform, domain map, A2A reference sequence and product scope |
| [open-source-strategy.md](open-source-strategy.md) | OSS release readiness, licensing, community and promotion plans |
| [engineering-intelligence.md](engineering-intelligence.md) | Planned synthetic Engineering Intelligence / Agentic SDLC reference scenario, boundaries and phase mapping |
| [engineering-intelligence-evidence.md](engineering-intelligence-evidence.md) | Status granularity, acceptance gates, negative tests and repeatable evidence template |
| [multi-domain-architecture.md](multi-domain-architecture.md) | Proposed Domain Intelligence (LangGraph), Engineering & Governance (Google ADK), A2A and healthcare/wellness boundaries |
| [roadmap.md](roadmap.md) | Capability-first delivery plan with LangGraph and optional Google ADK |
| [capabilities.md](capabilities.md) | Current platform coverage, existing equivalents, product improvements and gaps |
| [engineering/README.md](engineering/README.md) | Python, TypeScript, Go, algorithms, code quality and testing standards |
| [engineering/harness/README.md](engineering/harness/README.md) | Roles, skills, and review routing. Guidance only, not a runtime |
| [engineering/operations/README.md](engineering/operations/README.md) | Maintenance, incident, dependency, and release checklists |
| [delivery-workflow.md](delivery-workflow.md) | Requirements, OpenSpec-compatible proposals, ADRs, evidence and PR governance |
| [agents.md](agents.md) | Declarative manifests + `/v1/agents` how-to |
| [adk-runtime.md](adk-runtime.md) | Read-only Google ADK engineering-policy reviewer |
| [agent-runs.md](agent-runs.md) | Simulated acknowledgement ledger, approval, and recovery |
| [phase-6-system-design.md](phase-6-system-design.md) | Phase 6 container, sequence, state, redelivery, ERD, and Compose views |
| [phase-4-evidence.md](phase-4-evidence.md) | Phase 4 unit, eval, and Compose smoke record |
| [phase-6-evidence.md](phase-6-evidence.md) | Phase 6 ledger tests and the 2026-11-29 Docker run |
| [phase-7-evidence.md](phase-7-evidence.md) | Phase 7 telemetry, feedback loop, eval regression, ops evidence |
| [phase-8-evidence.md](phase-8-evidence.md) | Phase 8 MCP, separate processes, A2A, and eval evidence |
| [phase-9-cursor.md](phase-9-cursor.md) | Reviewed Phase 9 brief from main |
| [phase-9-derived-acceptance.md](phase-9-derived-acceptance.md) | Acceptance list the 2026-12-01 code followed |
| [phase-9-evidence.md](phase-9-evidence.md) | Phase 9 outbox, fence, and what was not started |
| [phase-10-evidence.md](phase-10-evidence.md) | One supplier-policy join and the processor deferral |
| [phase-11-evidence.md](phase-11-evidence.md) | Read-only MOCK review and what was not started |
| [phase-12-evidence.md](phase-12-evidence.md) | Compose/Helm recheck, broker decision, smoke, blocked backup |
| [productization-baseline.md](productization-baseline.md) | Integration gates before phases 13–16 |
| [phase-13-evidence.md](phase-13-evidence.md) | Synthetic enterprise evidence report |
| [phase-14-evidence.md](phase-14-evidence.md) | Synthetic SDLC review and manual patch |
| [phase-15-evidence.md](phase-15-evidence.md) | Synthetic wellness agents and limits |
| [phase-16-evidence.md](phase-16-evidence.md) | Client, quickstart, and release checklist |
| [productization-evidence.md](productization-evidence.md) | Combined status matrix |
| [phases-9-12-evidence.md](phases-9-12-evidence.md) | Matrix for Phases 9–12, including the final commands |
| [streaming-runbook.md](streaming-runbook.md) | Retention, deletion, and the backup command that was not run |
| [interop-runbook.md](interop-runbook.md) | Start, roll back, and measure the MCP and A2A processes |
| [operational-visibility.md](operational-visibility.md) | Agent SLI definitions and dashboard notes |
| [ops-runbook.md](ops-runbook.md) | Gateway outage, denied approval, stuck lease |
| [audit-design.md](audit-design.md) | Durable/tamper-evident audit design (not a certification) |
| [measurement-procedure.md](measurement-procedure.md) | Local latency/usage measurement procedure |
| [genai-gateway.md](genai-gateway.md) | LiteLLM gateway profiles and request path |
| [feature-flags.md](feature-flags.md) | Flagd / kill-switch |

ADRs: [ADR-011](../../architecture/adr/ADR-011-agent-manifest-registry.md) · [ADR-012](../../architecture/adr/ADR-012-genai-gateway.md) · [ADR-013](../../architecture/adr/ADR-013-feature-flags.md) · [ADR-014](../../architecture/adr/ADR-014-adk-runtime.md) · [ADR-015](../../architecture/adr/ADR-015-durable-agent-runs-and-approval.md) · [ADR-016](../../architecture/adr/ADR-016-mcp-a2a-interoperability.md) · [ADR-017](../../architecture/adr/ADR-017-transactional-outbox-and-optional-kafka.md) · [ADR-018](../../architecture/adr/ADR-018-python-stream-enrichment.md) · [ADR-019](../../architecture/adr/ADR-019-readonly-supplier-review.md) · [ADR-020](../../architecture/adr/ADR-020-single-node-kraft.md)

## System Design package

[System Design baseline](../system-design/README.md) — requirements, workload and sizing assumptions, current vs target topology, critical flows, reliability/security gates and architectural decision register. The package distinguishes evidence from unverified targets.
