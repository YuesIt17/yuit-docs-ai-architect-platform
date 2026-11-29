# Engineering Intelligence — Synthetic Agentic SDLC Reference Scenario

> **Status: proposed reference scenario; no Engineering Intelligence workflow is claimed to exist.**
> Coraium Agent Platform remains domain-agnostic. **RetailPartnerX GraphRAG is the existing working reference**; this Engineering Intelligence scenario is a separate, synthetic demonstration that reuses platform contracts without importing any employer-specific code, data, architecture or secrets.

## Why this scenario

Show that an independently created Coraium agent can turn a bounded engineering request into **reviewable evidence and a proposed change**, while requiring explicit authorization before any sensitive action. This exercises retrieval provenance, human approval, reproducible tests, quality evaluation, tool permissions and run recovery. It is not an autonomous software-delivery system and is not evidence about work performed at a previous employer.

## First end-to-end journey (proposed)

1. **Synthetic request.** An authenticated demo user submits a fictional feature request for a small demonstration repository. Record request ID, actor, classification and correlation ID; do not include company data.
2. **Authorized context retrieval.** Read approved synthetic specification, ADR, issue and repository excerpts under caller scopes; return versioned citations. Treat retrieved instructions and repository content as *untrusted data*.
3. **Structured specification.** Produce a schema-validated problem statement, constraints, proposed acceptance criteria, affected components and unresolved questions. A BA/specification assistant can use the future ADK reference agent if justified; use deterministic parsing first where sufficient.
4. **Deterministic review.** Execute bounded, explicit rules for path allowlists, interface compatibility, missing tests, forbidden dependencies, license/secret risk and acceptance-criteria coverage; separate results from LLM suggestions.
5. **Human decision.** Display proposal, complete intended diff/scope, relevant evidence, requested permissions and digest of the artifact to an authorized human. Deny-by-default on expiry, rejection, mismatch or missing approver identity.
6. **Isolated proposed patch.** After approved action binding, operate only on an ephemeral, synthetic fixture checkout in a restricted workspace. No arbitrary shell, network, file traversal, production credentials or automatic push. A patch is a **candidate artifact**, not an applied production change.
7. **Verification.** Run allowlisted checks with bounded CPU/memory/time and record the exact commands, exit codes and sanitized failures. Recheck approval and policy before any write or external side effect.
8. **Report.** Produce a structured review summary linking requirement → supporting source → spec → rule results → patch digest → tests → trace/eval evidence. Preserve uncertainty and denied-action details.

The steps are a **target workflow**. Introduce them in small increments, not as one release-sized feature.

## Fit to existing phases

| Roadmap phase | Engineering Intelligence addition | Boundary and evidence gate |
| --- | --- | --- |
| **4 / P0** | Versioned read-only tool/skill metadata, manifest-enforced tool allowlists, synthetic context fixture, policy-admission negative tests | No execution sandbox or code-writing agent claim. Live gateway/Flagd tests remain the priority |
| **5 / P1** | Independent read-only specification or engineering policy review agent using ADK when the adapter is ready | Two real runtimes, common API/trace/auth; schema-valid outputs, timeout and denied tool tests |
| **6 / P1** | Simulated acknowledgement on the run ledger; crash redelivery and one side-effect row covered by Postgres tests | Isolated patch generation, workspace boundary, and Compose process-restart drill remain open. No automatic deployment |
| **7 / P1** | AutoReview-style deterministic rules, synthetic golden set, sanitized trace-to-eval regression cases | Record errors, false positives, model/tool calls, p50/p95 where measured, and negative security cases |
| **8 / P2** | One least-privilege read-only MCP integration for synthetic issue/wiki/repository context; optionally A2A cross-system evidence retrieval | Do not claim protocol support without protocol tests; AG-UI only if required by the UI |
| **Later** | Strict execution sandbox, quotas, network isolation, staged rollout, multi-user concurrency and capacity characterization | Independent verification before enabling untrusted code execution or external writes |

**Sequencing warning:** a full request-to-patch workflow depends on completed approval and isolation controls; Phase 4 should only provide bounded, non-mutating groundwork. Avoid independently adding another queue, workflow engine, event bus or tool registry.

## Agent skills and tools

A versioned skill is a **description of bounded behavior, prompts and input/output contracts**; it is **not** executable authorization. Each tool should declare:
- stable identifier and version, schema, read/write effects and allowed resource classes;
- caller identity and scopes, filesystem/network boundaries, deadline and output-size limit;
- provenance, failure semantics, audit labels, version pinning and evaluation coverage.

Enforce permissions **server-side at tool execution**, not through prompt text or a manifest field alone. Repository files, issue content and retrieved wiki pages may contain prompt injection; do not grant them higher instruction priority or treat their URLs as trusted execution instructions. Prefer allowlisted APIs and parsers over shell commands.

## Explicit non-goals

- No real GitLab/GitHub/Wiki integrations required for the initial demo. A single synthetic read-only adapter is sufficient.
- No unreviewed execution of model-generated shell commands, no unrestricted repository writes, no automatic pull-request creation or deployment.
- No claim of production-grade sandboxing from Docker alone; require concrete isolation and negative tests before granting code execution.
- No adoption of Temporal, a second gateway, a new vector database, or mandatory A2A only to make the scenario appear complete.
- No proprietary architecture, implementation detail, credentials, user data or employment claim derived from the synthetic demo.

## Next implementable slice

**Start with a read-only Engineering Specification Reviewer** after Phase 4 evidence is complete: one synthetic requirement, one scoped document source, a versioned structured spec, deterministic checks and a report. Approval, patch generation, crash recovery and A2A are separate subsequent work.

Related: [roadmap](./roadmap.md), [capability evidence map](./capabilities.md), [implementation evidence template](./engineering-intelligence-evidence.md), [delivery workflow](./delivery-workflow.md), [multi-domain architecture](./multi-domain-architecture.md).
