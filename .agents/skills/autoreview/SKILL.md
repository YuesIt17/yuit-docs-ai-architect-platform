---
name: autoreview
description: >-
  Points at the existing deterministic Coraium spec AutoReview and records that
  a same-model reread is self-review. Use when reviewing a synthetic engineering
  spec or when someone asks for an automatic independent review.
---

# Autoreview

Two different things share this name. Do not merge them.

## Product AutoReview

`review_spec` in `app/backend/kp/products/engineering/autoreview.py` scores a `Specification` for the synthetic ISSUE-14 slice. It is deterministic. It does not execute patches. Patch execution is `NOT_IMPLEMENTED` (ADR-022).

Use it only for that product path. Do not reimplement the scorer in a prompt.

## Repository review

A second prompt in the same session is self-review. Label it that way. Independent review means a human or a separate session that did not author the change.

For a security-oriented pass, use `/security-review`. For boundaries, use `/architecture-review`. Built-in `/review-bugbot` and `/review-security` are Cursor product reviewers. They are still not the human founder.

## Stop

Do not approve a release. Do not treat a model score as an ACL proof. Do not mark a live gate passed because a unit test passed.

## Example

`/autoreview` on a fixture spec: read `review_spec` and the tests around `tests/test_productization.py` if present. Report the function result, not a new rubric.
