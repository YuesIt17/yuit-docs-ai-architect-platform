# Cursor execution brief — Engineering Lab M1–M6

**Status: PLANNED / local-first.** This is a coordinated implementation assignment for the fictional Stream Intelligence reference on Coraium, not a Netflix architecture, employment claim, or production deployment. Read the [charter](stream-intelligence-lab.md) and [Sprint 01 discovery brief](stream-intelligence-sprint-01.md). The human founder is the Senior Engineering Manager and final decision owner.

## Goal and scope

Deliver a small, working, reusable agent platform for two reference domains, with scoped state, a measurable learning loop, reliable execution, and a documented paved road for developers. Keep RetailPartnerX intact. Preserve local/closed defaults, the existing runtime choices, and the independent [Phases 21–24 cloud plan](../../phases-21-24-cursor.md). **No AWS/GCP apply, Cloudflare deployment, DNS/Tunnel changes, real inference calls, paid resources, public publishing or merge during this assignment.** Cloud verification is a subsequent owner-approved activity. Cloud-ready configuration is not cloud-ready runtime evidence.

## Team operating contract

Read repository [AGENTS.md](../../../../AGENTS.md), [role catalog](roles.md), [permissions](permissions.md), [workflows](workflows.md), [capabilities](../../capabilities.md), [roadmap](../../roadmap.md) and the existing [cloud plan](../../phases-21-24-cursor.md). Map assignments to existing skills; do not create a second harness, tracker, gateway, scheduler or production agent workforce. The coordinator handles sequencing; Staff/architecture reviewer recommends options; AI/runtime engineer owns bounded code; data engineer owns persistence; security reviewer is read-only; SDET and eval engineer own checks; SRE owns local operational evidence; tutor is opt-in. The founder approves architecture, authorization changes, dependencies, migrations, live operations and release. One writer per path/worktree. Separate reviewer sessions where available, otherwise label self-review. Never invent work by role profiles.

Run Sprint 01 discovery first. Record the current commit, clean/dirty worktree, actual source paths, feature flags, commands and evidence. Return the reuse decision and scope for owner approval before implementation; do not assume broad approval from this document. Once scope is approved, implement the approved milestones in dependency order, with reviewable commits and checkpoints. Stop for contract/auth changes, migrations, dependencies, privileged operations or unanticipated cost, according to existing permissions. Do not overwrite concurrent work. Use OpenSpec-compatible proposal/design/tasks and behavioral specs only as justified; use existing ADRs or new ADRs for material decisions, not a second decision log.

## Sequence

M1 establishes the contract and the first small read-only reference consumer. M2 adds only memory actually needed by that consumer. M3 closes a reproducible evaluation feedback loop. M4 extends reference coverage. M5 verifies local operational readiness and prepares the cloud handoff; M6 validates developer experience. M5 local and M6 may proceed independently after M4 where dependencies allow. Live AWS/Cloudflare work comes **after the founder's review of M1–M6**, using Phases 21–24. No new numbered product phases.

### M1 — Agent Foundations / paved-road contracts (P0)

**Owner:** Staff + Agent Runtime Engineer; Security/SDET review.

Baseline: existing AgentManifest, registry, admission, dispatcher, LangGraph/ADK and deterministic runtime support, model client/gateway, MCP/A2A and Python SDK. Inspect real code. The current manifest has a fixed runtime enum and retail-oriented role enum; do not bypass admission or invent arbitrary roles. The existing durable run ledger handles one simulated policy acknowledgement, not generalized agent turn resume. Preserve this distinction.

- Map existing public API, discovery, manifest/version, runtime invocation, typed request/result/error contracts, context propagation, tool authorization, timeouts, cancellation and trace IDs. Reuse rather than rewrite. If a new adapter or versioned contract is required, propose migration and compatibility first.
- Add a default-off fictional streaming incident investigator via the approved runtime and registration path. Use read-only original fixture records for playback error metrics, a release timeline, runbook and service dependencies. Return structured facts with evidence IDs, hypotheses, uncertainty and safe human diagnostic suggestions. No actual video platform, production actions or invented diagnosis.
- Explicitly scope caller and workload identity, tool allowlist, data classifications and model alias; enforce at the server/tool/retrieval boundary. Keep closed mode and no external fallback. A manifest is not an enforcement mechanism.
- Compare reuse / adopt / build, including no change. Do not generalize durable execution or add a new runtime unless a concrete contract requires it.
- **Exit evidence:** registration and invocation via existing API; role/tool denial before data enters context; invalid schema, timeout and unavailable-tool behavior; original retail regression; reproducible fixture result and source map. Record whether execution is deterministic/MOCK or actual local inference.

### M2 — Scoped agent state and memory (P1)

**Owner:** Memory & Data Engineer + Runtime; Security review.

- Distinguish request, session, runtime checkpoint, durable run ledger, and cross-run memory. Existing session_id is correlation, not universal runtime state. No checkpoint interchange promise between ADK and LangGraph.
- Start with a synthetic incident case note: user explicitly saves a verified observation for later permitted retrieval. If the reference has no real need for cross-run memory, document the decision and test the existing session scope instead.
- Define ownership keys (subject/tenant-like fixture scope, agent, purpose), consent or explicit save, provenance, source version, TTL/retention, deletion/revocation and conflict handling. Do not store raw chain-of-thought, secrets or unrestricted conversation dumps. Reuse PostgreSQL or current storage only if justified; migration approval required.
- Provide deny-by-default read/write access. Revalidate source permissions at read time, fence stale or revoked records, and avoid cache leakage. Separate checkpoint recovery from memory reuse.
- **Exit evidence:** same-scope retrieval, cross-scope denial, expired/deleted/revoked memory absent from context, duplicate/idempotent write behavior, restart persistence if implemented and actually tested, documented cleanup. Memory mock is not DB proof; domain isolation is not tenant isolation.

### M3 — Agent Learning Loop (P0)

**Owner:** AI Evaluation Engineer + SDET; SRE and Security review.

- Extend the existing Phase 7 telemetry and feedback CLI rather than replacing them. Record a versioned, sanitized execution trajectory (run/request correlation, agent/prompt/tool/model versions, tool name and outcome, allowed evidence IDs, timing, outcome and bounded usage). Do not record hidden reasoning or raw sensitive prompts. Keep telemetry cardinality bounded.
- Add fixture-only recorded-tool replay: recorded input/result stubs, no real side-effect repetition, no claim of deterministic LLM reproduction. Distinguish replay of SSE events from rerunning a model or workflow.
- Start with golden cases for supported conclusion, insufficient evidence, contradiction, injection-like evidence, ACL denial, unavailable tool/model and regression. Judge scores are supplemental; security/contract failures are hard gates.
- Human reviews a sanitized failed case, promotes it once, proposes a versioned improvement, runs baseline vs candidate evals, and decides rollout/rollback. No autonomous prompt or model changes; reuse feature flags where safe. Do not call start-only kill switches mid-run cancellation.
- **Exit evidence:** one full trace-to-reviewed-case-to-regression cycle; duplicate promotion denial/dedup; deliberate quality mutation fails gate then restore passes; trace redaction and forbidden-tool checks; versioned comparison with sample counts and model mode. No fabricated A/B metrics or live judge scores.

### M4 — Streaming & Entertainment reference consumers (P1)

**Owner:** AI Engineer + Product Analyst; Staff and Security review.

Keep Stream Intelligence fictional and original. Extend the first incident investigator into a small reference set only after M1–M3 are stable:

| Reference consumer | Purpose | Read-only evidence |
| --- | --- | --- |
| Streaming Incident Investigator | Explain a fictional playback failure and propose diagnostic checks | Metrics fixtures, deployment timeline, runbooks |
| Content Operations Assistant | Find applicable fictional content availability and metadata policy | Catalog fixtures, policy documents, provenance |
| Engineering Policy Reviewer | Review a fictional rollout/spec against engineering rules | Versioned specs, runbooks, policy fixtures |

Reuse the existing engineering reviewer when possible. Choose runtime per agent based on task, not brand. Use LangGraph for structured retrieval when useful and Google ADK for a bounded reviewer when useful. Demonstrate one cross-runtime A2A delegation only if it answers a real evidence need; reuse the existing protocol pattern, explicitly distinguish the existing supplier fixture proof from new streaming evidence. MCP provides scoped tools/resources, not unrestricted credentials; verify tool authorization and provenance. No write-capable production remediation, real content/customer data, Netflix APIs, scraping or claims of Netflix internal systems.

- **Exit evidence:** at least two reference consumers on the same core API, no fork; scoped evidence for each; negative cases; one optional A2A task and returned artifact with recorded protocol/timeout/denial results if implemented (otherwise deferred explicitly); existing retail behavior preserved. Third reference may reuse existing reviewer, not a mandatory new service.

### M5 — Production Engineering / local release candidate (P0)

**Owner:** Platform SRE + Runtime/Data Engineers; SDET/Security review.

- Inventory remaining verification gaps from earlier phases. Execute approved local tests, service contract/failure tests, architecture tests and eval gate; run approved Compose/Helm runtime smoke only when environment and human permission allow. Keep mock evidence separate from live local services.
- Test bounded retries, duplicate event handling, timeouts, failure propagation, graceful degradation, queue/backpressure and workload limits where used. Reuse existing durable-run and streaming correctness tests; do not claim general durable agents or Kafka exactly-once. Verify restart/restore and revoke paths only where actually exercised. A single idle restore does not establish an RTO.
- Reuse OpenTelemetry/LGTM; show sanitized trace/metrics, latency breakdown and failure drill; baseline a small fixed workload and report p50/p95/p99, errors, model mode, sample count, hardware and limitations. No invented production SLO. Draft incident runbook and a clearly labeled simulated postmortem.
- Validate Helm, configuration, secrets references, identity and network-policy design. Rendered manifest is not enforcement proof. Local integration tests do not imply AWS/GCP deployment. Reconcile with existing Phases 21–24: list remaining provider-specific adapters, infrastructure prerequisites, scoped Workers AI token and owner-approved cost/teardown gates. Do not duplicate or silently amend that implementation plan.
- **Exit evidence:** reproducible local release-candidate checklist, regression/eval results, failure/recovery evidence and open blockers. If runtime gates cannot be executed, mark BLOCKED/NOT_VERIFIED; no status promotion or release tag. Output cloud handoff checklist; all real cloud operations remain pending owner review.

### M6 — Platform as a Product / developer experience (P1)

**Owner:** AI Platform Engineer + Technical Writer + Product Analyst; Staff/SDET review.

- Reuse existing `sdk/python/coraium/client.py`, manifests and onboarding docs. Do not promise publication or licensing not approved. Provide a small versioned template and local quickstart to register, authorize, invoke and evaluate an example agent without editing shared runtime internals where possible. If a fixed allowlist requires changes, document exactly what and why instead of weakening it.
- Demonstrate a second consumer onboarding using the same API and template, including error handling, token/role setup, opt-in external model policy, tests, trace IDs, and safe rollback/default-off. Distinguish chat SSE reconnect (new invoke in current SDK) from durable ledger event replay.
- Add a documented support/ownership model, feedback intake, build/adopt criteria and baseline measurement procedure for time-to-first-success, golden-case pass rate, cost/latency per run and forbidden-access denials. Measure only what actually runs; no claimed org adoption.
- **Exit evidence:** clean local checkout onboarding (or documented environment blocker), sample invocation, SDK contract tests, failure/denial checks, onboarding feedback and measured baseline if available. No package publish, public launch, or autonomous merge.

## Cross-milestone checks and review package

For each milestone: proposal/decision, bounded changed paths, commit(s), commands/results, negative tests, remaining blockers, rollback, and learning note when requested. Preserve prior evidence and defaults. Use current repo commands from AGENTS.md (Ruff, pytest, evals.run_eval, architecture tests; BFF/frontend checks when affected). Keep lockfiles synchronized if approved dependencies change. Rebuild generated diagrams through the existing pipeline when required; sync presentation and capability/roadmap claims only to measured evidence.

Use milestone statuses PLANNED / IN_PROGRESS / IMPLEMENTED / MOCK_TESTED / RUNTIME_VERIFIED / BLOCKED / OWNER_ACCEPTED as separate evidence fields, not a single misleading progress number. Mark RUNTIME_VERIFIED only for the precise tested profile. For every acceptance criterion name the test/command, actual result, version, mode and residual risk. If local environment blocks work, report the exact blocker instead of faking a pass.

Final review for the Senior EM:
1. One-page executive update: outcomes, risk, decisions needed and proposed priorities.
2. As-is versus after diagram, ADRs and contract compatibility.
3. Per-milestone acceptance matrix and actual local evidence.
4. Security and reliability gaps, migration/rollback notes, independent-review status.
5. Developer onboarding demonstration, evidence-based metrics, and cost assumptions.
6. Cloud handoff: reconcile Phases 21–24; AWS EKS reference, optional GKE portability, approved Cloudflare Workers AI route via LiteLLM, private edge/Tunnel, managed data plane only if needed. No live credentials in repo, no spend, no cloud deployment until owner approval.

**STOP at the final review.** The founder reviews the implementation, then decides whether to proceed with the existing cloud delivery brief and [owner setup](../../cloud-lab-owner-setup.md). This assignment is a plan, not an assertion that milestones have been implemented.
