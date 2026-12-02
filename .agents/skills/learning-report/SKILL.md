---
name: learning-report
description: >-
  Writes an optional one-page learning note for a meaningful Coraium change,
  tied to a real commit and files. Use when the user asks for a learning report
  after a non-trivial PR. Skip trivial edits.
disable-model-invocation: true
---

# Learning report

Use the public template at [learning-report-template.md](../../../docs/learning/academy/learning-report-template.md). Private answers stay in `docs/learning/private/` (gitignored).

## Include

- Change summary and why, including the tradeoff.
- Commit SHA and the files and symbols.
- One invariant and one failure mode.
- One language feature the change actually uses.
- A small exercise. Do not print the solution.
- One interview question.
- Evidence status: what command ran, and what remains not verified.
- Next review. Suggested interval is 1, 3, 7, or 14 days. The learner may change it.

Three to five concepts. About one page. Do not invent learner scores. Progress stays `not started` until the human demonstrates it.

## Skip

Formatting-only diffs, generated diagrams, lockfile churn with no behavior change.

## Stop

No personal data. No secrets. Do not commit the private progress file.

## Example

`/learning-report` for commit `396b603` (synthetic product slices, pull request 23). Match [pr-23-synthetic-products.md](../../../docs/learning/academy/reports/pr-23-synthetic-products.md). Do not treat that note as a grade.
