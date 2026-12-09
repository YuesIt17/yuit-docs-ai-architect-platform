# Coraium Agent Platform Engineering Lab

**Status: initiative charter / proposed operating model.** An independent fictional streaming-and-entertainment engineering simulation inspired by public industry roles. No Netflix affiliation, employment, proprietary architecture, customer data or production access is implied. Coraium remains the platform; **Stream Intelligence** is a new synthetic reference consumer, not a replacement for RetailPartnerX.

## Mission and decision authority

Build a reusable, secure paved road for teams developing agents: register, authorize, execute, observe, evaluate and safely evolve agents using common platform contracts. The human founder acts as Senior Engineering Manager in the simulation and retains technical direction, architecture approval, security exceptions, spending, merge and release authority. Use the existing [role catalog](roles.md), [permissions](permissions.md) and [workflows](workflows.md). These are advisory role profiles, not separate running processes, enforced sandboxes or independent employees. Start agents in separate Cursor sessions only where available and useful; otherwise run the roles sequentially and label self-review.

## Team and responsibilities

| Seat | Existing role / skill entry point | Accountable delivery |
| --- | --- | --- |
| Human Senior EM | Human architect / platform engineer | Product vision, constraints, prioritization, decisions, acceptance |
| Staff Engineer | Architecture reviewer / architecture-review | Contract boundaries, trade-offs, build vs adopt recommendations |
| Delivery coordinator | Engineering coordinator / task-triage | Bounded tasks, dependency order, status, evidence |
| Agent Runtime Engineer | AI engineer / langgraph-adk | Admission, invocation, lifecycle, runtime adapter contracts |
| Memory & Data Engineer | Data engineer / postgresql-data, neo4j-qdrant, kafka-outbox | Knowledge and state lifecycle, provenance, isolation |
| AI Platform Engineer | AI engineer / mcp-a2a | Registry, model gateway, scoped tools, developer onboarding |
| Security Engineer | Security reviewer / security-review | Identity, authorization, trust boundaries, negative cases |
| AI Evaluation Engineer | AI evaluation engineer / ai-evaluation | Golden cases, trajectory-to-eval feedback, quality gates |
| Platform SRE | SRE / platform support / observability, kubernetes-helm | Deployability, SLOs, failure handling and runbooks |
| SDET | SDET / test-and-regression | Focused contract, failure and regression tests |
| Engineering Tutor | Engineering tutor / code-walkthrough | Opt-in learning exercises, no production edits |

Start with coordinator, Staff, one implementation owner, SDET and human. Activate other roles on demand. One writer per file/worktree; reviewers receive the same immutable diff and test evidence. Use separate sessions for independent review and accurately record whether that happened.

## Strategy

- Reuse the existing LangGraph/ADK choice per agent, A2A interoperability, MCP tool boundary, registry, direct/LiteLLM model path, durable-run ledger, GraphRAG, feedback CLI, OTel and Helm. Inspect the actual implementation before claiming a capability. See [capabilities](../../capabilities.md).
- Maintain closed/MOCK by default. Keep [Phases 21–24](../../phases-21-24-cursor.md) and the [Cloudflare + AWS target](../../target-cloud-architecture.md) as the only cloud-delivery track. No duplicate gateway, scheduler, agent platform, cloud stack or second issue tracker.
- Keep the platform domain-agnostic. Reference consumers must use the existing public contracts; extract shared behavior only when at least two real consumers justify it. Do not fork runtime code for streaming.
- Use only original fictional incidents, services, policies, telemetry and knowledge documents. Never copy employer content, credentials, personal information or real customer traffic.

## First internal customer: Streaming Operations

**Product question:** A fictional streaming service has a spike in playback-start failures following a release. Can an agent assist an on-call engineer in collecting evidence, suggesting hypotheses and proposing next diagnostic steps, without changing production?

Initial journey: synthetic incident ticket -> authorized agent admission -> read-only evidence tool / retrieval -> structured incident brief (observations, evidence IDs, hypotheses, uncertainty, recommended human checks) -> sanitized execution trace -> golden-case evaluation -> human review -> regression case for a corrected result.

No real video service, recommendation engine, billing engine or live operations are required. No operational write tools, automated remediation or unrestricted shell. A2A is a candidate for a later bounded cross-runtime evidence request; do not make a single agent depend on A2A just for demonstration.

## Milestones (proposed, not new numbered product phases)

| Milestone | Outcome | Gate |
| --- | --- | --- |
| M0 Team charter | Scope, roles, first discovery sprint | Human review; one task owner per deliverable |
| M1 Paved-road foundations | Smallest common contract validated by RetailPartnerX and Stream Intelligence | Source-based gap assessment, contract tests, no core fork |
| M2 State and memory | Scoped session/run/cross-run memory only as needed | Ownership, retention/deletion, provenance, negative ACL tests |
| M3 Learning loop | Structured trajectory -> reviewed case -> eval -> versioned improvement -> gated rollout | Reproducible regression and denial, no autonomous prompt/model changes |
| M4 Reference consumers | Read-only streaming incident agent first; other consumers only after evidence | Grounded answer, abstention, role denial, second-consumer reuse |
| M5 Operational readiness | Reuse existing cloud Phases 21–24 | Approved real cloud tests, budget and teardown; no readiness claim from IaC |
| M6 Platform as a product | Onboarding, reusable templates, feedback and adoption measurement | A second consumer can onboard using documented contracts |

Order is flexible after discovery; keep the first end-to-end slice small. Cross-run memory and generalized trajectory replay are not prerequisites for an initial read-only agent. Replay means deterministic recorded-tool simulation unless side-effect isolation is proven.

## Operating cadence

Sprint planning: human approves one outcome and non-goals. Coordinator routes one bounded task. Staff produces an options memo, including do-nothing, reuse, and build. Human chooses. Engineer changes only approved paths; SDET checks failures; reviewer reports defects or evidence gaps. Demo shows commands, artifacts, and what was not verified. Human accepts or rejects. Retrospective chooses one improvement, not a new framework.

Report each task: owner, goal, status (PROPOSED / IN_PROGRESS / BLOCKED / REVIEW / ACCEPTED), evidence (file/symbol, command/result, commit/PR), decisions needed, remaining risks. Product capability statuses follow the existing evidence taxonomy. Track work in existing OpenSpec and GitHub PRs; no parallel project management system.

Measure time to onboard a second agent, percentage of golden scenarios passing, zero forbidden retrieval/tool calls in the defined test suite, trace completeness, model/tool latency and cost per synthetic run, and recovery behavior. Establish baselines before setting targets. These are proposed measurements, not achieved metrics.

**Start here:** [Sprint 01 Cursor brief](stream-intelligence-sprint-01.md). Continue with the [M1–M6 execution brief](stream-intelligence-m1-m6-cursor.md). Complete local review before owner-approved AWS and Cloudflare operations under Phases 21–24. This charter does not start agent processes, cloud services or autonomous execution.
