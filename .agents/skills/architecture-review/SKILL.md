---
name: architecture-review
description: >-
  Reviews Coraium boundaries, ADR invariants, and tradeoffs without editing the
  change. Use for architecture review, ACL or runtime boundaries, or when the
  user asks whether a design still matches an ADR.
---

# Architecture review

Read-only. Say whether this pass is human, a separate session, or self-review. Self-review is not independent assurance.

## Procedure

1. Read the ADR the change claims to follow. Registry: `architecture/adr/README.md`.
2. Read the symbols the ADR names. Prefer `kp/agent/graph.py`, `kp/runs/models.py`, `kp/streaming/fence.py`, `kp/security/rbac.py` when they are in scope.
3. List invariants that the diff can break.
4. Split findings into confirmed defects and hypotheses.
5. Name the test that would decide a hypothesis. Do not invent a passing result.

## Artifacts

A review note: files, symbols, confirmed issues, hypotheses, residual risk.

## Verify

Every confirmed defect cites a path that exists in the tree under review.

## Stop

Do not edit production files in this pass. Do not approve a security exception or a release.

## Example

`/architecture-review` on a PR that touches `authorize_streaming_read`. Compare it with `can_access` and ADR-017. Do not claim live Kafka if the evidence file still says it was not run.
