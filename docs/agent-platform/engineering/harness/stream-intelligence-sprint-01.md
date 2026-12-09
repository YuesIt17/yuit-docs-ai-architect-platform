# Sprint 01 — Platform discovery and first reference slice

**Status: READY FOR DISCOVERY / implementation requires human decision.** Use this document as the first Cursor Agent task for the [Engineering Lab](stream-intelligence-lab.md).

## Prompt for Cursor

You are the Engineering Coordinator for Coraium Agent Platform Engineering Lab. The human founder acts as Senior Engineering Manager. Read repository AGENTS.md first, then the harness role catalog, permissions and workflows. Use existing skills; do not install a new agent framework or create a separate orchestrator.

**Mission:** propose the smallest streaming incident investigation agent that proves existing shared platform capabilities can serve a second domain. Use original fictional evidence only. Keep all existing retail behavior and the local/closed profile intact. The AWS + Cloudflare delivery plan remains separate. Do not claim that Coraium is deployed at Netflix or that the simulation uses Netflix internal systems.

### Step A — discovery (read-only)

1. Record the current branch/commit and working tree. Do not overwrite another task's changes. Check whether the relevant cloud and earlier hardening changes are actually merged.
2. As coordinator, use task-triage. Inventory the actual paths and symbols for AgentManifest/registry/admission, runtime dispatch, existing deterministic agents and LangGraph/ADK adapters, tool authorization, identity, model client/LiteLLM, durable runs, knowledge ACL, traces/eval feedback and the existing engineering reference.
3. For each capability label evidence as DESIGN_ONLY, CONFIGURED, MOCK_TESTED, RUNTIME_VERIFIED or NOT_VERIFIED, with source paths and previously recorded commands where available. Prior reports are not newly executed tests.
4. As Staff/architecture reviewer, compare three options: reuse deterministic/read-only tools and current runtime; add a thin LangGraph reference adapter; add a new generalized runtime. Recommend the smallest option that satisfies the acceptance contract; explicitly justify rejected alternatives. Do not change runtime or API during discovery.
5. Ask the security reviewer for a threat model: cross-role leakage, prompt injection in incident evidence, unauthorized tool execution, identity propagation, egress, telemetry redaction. Scope mitigation to the read-only slice.
6. Ask the eval engineer/SDET to propose a tiny golden dataset, including supported diagnosis, insufficient evidence, contradictory evidence, injected instructions and forbidden record access. Every expected answer must reference approved fixture IDs; hypotheses are not facts.
7. Produce a dependency-aware backlog and a proposed list of exact editable files. If independent sessions are not available, label these as sequential simulated roles / self-review.

### Deliverable and human decision gate

Return a concise engineering review in the Cursor session (or an owner-approved docs-only PR):

- As-is contract map with exact file/symbol references and verified vs unknown status.
- Proposed logical request sequence and why it reuses rather than forks the platform.
- Build/adopt/reuse decision, alternative costs and material risks.
- One thin vertical slice, test cases, explicit non-goals, proposed files, rollback/default-off plan and dependencies.
- Named human decisions required, including any contract/auth changes.

**STOP here.** No application edits, network requests beyond approved repository reads, new dependencies, Docker startup, provider calls, migrations, Terraform, deployment or merge. The human approves the specific bounded implementation next. If discovery identifies a blocker, report it rather than broadening permissions.

### Step B — after separate approval of scope

Follow the [coordinated M1–M6 execution brief](stream-intelligence-m1-m6-cursor.md) after the owner accepts discovery and the bounded scope.

Follow existing OpenSpec workflow if behavior crosses a contract. Use an existing supported runtime and registration path, no new generic abstraction unless a second consumer needs it. Keep tools read-only and use synthetic incident data (e.g. fictional video-start errors, release version, regional metrics and runbook entries). Enforce permissions before retrieval/tool execution. A successful response separates observed facts with evidence IDs from uncertain hypotheses and safe human diagnostic recommendations; insufficient evidence yields explicit abstention. Preserve current defaults and don't add actual production actions.

SDET runs the focused new tests plus nearest retail regressions and applicable existing quality gates from AGENTS.md. Eval engineer produces reproducible golden-case results. Reviewer checks the immutable diff, cites findings by file/symbol and identifies whether review was separate or self-review. SRE proposes trace/metric evidence without leaking raw prompt or credentials. Capture exact command, result, model mode, commit and unverified integration. Human accepts the PR; no automatic merge.

### Candidate acceptance criteria (to refine at decision gate)

- Existing approved API and registration path admit the synthetic streaming agent without breaking RetailPartnerX.
- Authorized read-only synthetic evidence retrieval supports a structured incident brief with verifiable evidence IDs.
- Missing/contradictory data does not become an invented root cause; injection-like evidence cannot grant new privileges.
- Unauthorized record/tool requests denied before model context; external model route remains disabled in closed mode.
- No write or remediation tool; no actual service access. Runtime choice and any state persistence explicitly documented.
- Reproducible golden test results and sanitized trace/evidence; existing regression check results accurately recorded.
- Any future trajectory replay, cross-run memory, A2A or managed inference work is an independently scoped follow-up, not a condition for this slice.

## First stand-up report

| Seat | Assignment | State at kickoff |
| --- | --- | --- |
| Coordinator | Inventory contracts and assemble dependency order | READY |
| Staff | Options and reuse decision | WAITING for inventory |
| Security | Threat model / negative cases | READY for discovery |
| Evaluation / SDET | Draft golden cases and acceptance tests | READY for discovery |
| Implementation owner | Implement only approved slice | BLOCKED on human decision |
| SRE | Observability and rollout review | WAITING for proposed slice |
| Human Senior EM | Review proposal, approve scope or change direction | DECISION OWNER |

No agent has independently performed these assignments just because this document exists. The first meeting outcome is a real discovery report, not a fictional status update.
