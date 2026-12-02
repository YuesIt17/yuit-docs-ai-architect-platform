---
name: openspec-delivery
description: >-
  Writes an OpenSpec-compatible proposal, design, and task list for a Coraium
  change without adding the OpenSpec CLI. Use when a change crosses a contract,
  security boundary, or public behavior, or when the user asks for a spec.
---

# OpenSpec delivery

Follow [delivery-workflow.md](../../../docs/agent-platform/delivery-workflow.md). The CLI is not required. Small fixes stay a PR description plus tests.

## Procedure

1. Create `openspec/changes/<feature>/proposal.md` with the problem, the user, boundaries, and non-goals.
2. Add `design.md` with component responsibilities and links to ADRs. Do not paste the ADR.
3. Add `tasks.md` as a checklist with evidence for each slice.
4. Add `specs/` only when a behavior MUST be testable and is not already specified.
5. An ADR is separate, and only for a hard-to-reverse choice.

## Artifacts

The three Markdown files. Update the roadmap only when the scope of a phase changes.

## Verify

Links to ADRs and code resolve. Requirements that lack a test are marked not verified, not done.

## Stop

Do not add a dependency because a spec mentioned a product name. Do not publish.

## Example

`/openspec-delivery` for a change to streaming read authorization. Proposal states `STREAMING_KNOWLEDGE` stays off by default.
