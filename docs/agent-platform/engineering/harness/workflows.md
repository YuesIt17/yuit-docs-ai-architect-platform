# Workflow templates

Use the existing OpenSpec folders and the existing product AutoReview. Do not invent a second tracker.

Human gates: unclear scope, ACL or auth changes, schema or migration, new dependencies, anything in the release or security-exception column of [permissions.md](permissions.md).

## Feature delivery

1. Coordinator: `task-triage`. If the change crosses a contract, write `openspec/changes/<feature>/` (`proposal.md`, `design.md`, `tasks.md`) via `openspec-delivery`.
2. ADR only when the tradeoff is hard to reverse ([delivery workflow](../../delivery-workflow.md)).
3. Human accepts the boundary.
4. Engineer implements. SDET adds the negative case.
5. Run the allowlisted check. Update the capability or evidence page if a status changes.
6. Rollback note: flag default, revert commit, or the down migration that already exists. Do not invent a new migration in the same breath as the feature.
7. Human merges. No automatic merge.

## Bugfix

1. Reproduce with the smallest existing test, or say the failure was not reproduced.
2. Name the invariant and the file.
3. Patch that path. Avoid unrelated cleanup.
4. Re-run the test that failed and the nearest regression file.
5. Evidence: command, result, and what was not run.

## Architecture decision

1. `architecture-review` reads the current ADR and the code it names.
2. Draft a new ADR. Supersede. Do not silently rewrite history.
3. Human accepts. Link the ADR from the roadmap or the spec. Do not copy the ADR into the spec.

## Incident triage

Use the existing [ops runbook](../../ops-runbook.md). Phase 20 adds `docs/agent-platform/engineering/operations/incident.md` beside it. Read-only diagnosis. Human approval before any remediation. No destructive cleanup.

## Dependency review

1. Read the lockfile diff and the changelog. Do not upgrade as a side effect of reading.
2. `security-review` looks for secrets and ACL regressions in the diff.
3. Human decides whether to bump. No CVE claim without a current advisory identifier and the version that is actually locked.

## Learning session

1. Tutor only after the learner asks (`/code-walkthrough`).
2. Follow `docs/learning/academy/README.md` once that curriculum exists. Until then, use `/code-walkthrough` and stay on the file the learner named.
3. Scratch files only. Production stays untouched unless the learner switches to a normal feature workflow and approves it.
4. Progress stays in `docs/learning/private/` (gitignored).
