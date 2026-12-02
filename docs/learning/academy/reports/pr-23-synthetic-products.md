# Learning report — pull request 23

Public sample. No learner sat this report. Every progress cell is `not started`. Answers are not invented.

<!-- source_commit: 396b603662c825f05b8169a2487b78a4935aa097 -->

## Change

- **Commit:** `396b603662c825f05b8169a2487b78a4935aa097` (`feat: add synthetic product slices on the shared agent platform`). Merged to `main` as pull request 23 (`1cf77d9`).
- **Files and symbols:** `kp/products/dispatch.py` `run_product` callers, `kp/agents/runtime.py` fixed entrypoints, `kp/products/engineering/autoreview.py` `review_spec`, `kp/api/products.py`, `sdk/python/coraium/client.py`. Manifests under `app/backend/agents/`.
- **Summary:** Enterprise, engineering, and personal demos call the existing registry and run ledger. The engineering candidate is patch text.
- **Why:** A second product on the same admission path shows the platform is not only GraphRAG. Tradeoff: the slices are synthetic and in-process. They are not a clinical device, not a license, and not patch execution. ADR-021, ADR-022, and ADR-023 record those limits.

## Concepts

1. Fixed entrypoints instead of importing a path from the request (`runtime.py`).
2. Deterministic review (`review_spec`) versus an LLM judge.
3. Idempotent run create on the existing ledger (phase 16 evidence: `202` then `200`, same `run_id`, in process).
4. A secret canary that the reader must refuse (`fixture_repo/secrets.env`, `SecretDenied`).
5. Evidence labels: PASS in process is not a live broker or a release.

## Invariant and failure

- **Invariant:** Product code does not choose an arbitrary Python import from user input. Revoke and guest denial still apply on the enterprise report path (phase 13 evidence).
- **Failure mode:** `IsolationNotProven` / patch execution left unimplemented. Running the patch text would skip the isolation gate ADR-022 refuses to open.

## Language feature

Pydantic or dataclass boundaries are already the house style. This change's visible Python feature to study is a small module of plain functions (`dispatch.py`) plus typed errors in `kp/products/errors.py` (`AccessDenied`, `IsolationNotProven`). Confirm the base classes in that file before you call them a hierarchy in an interview.

## Exercise

In `tmp/learning/`, write a function that accepts only the strings `enterprise`, `engineering`, `personal`, and `onboarding`, and raises `ValueError` otherwise. Do not read `dispatch.py` until your four accepts and one reject work. Then compare. The production function does more than this allowlist.

## Interview question

Why is a deterministic scorer a better gate than a model score for "did this spec cite a source"? What do you still need a human for?

## Evidence

- **Recorded in the repo, not re-run for this note:** phase 13–16 evidence files and `productization-baseline.md`. Phase 16 quickstart printed `allowed=200 denied=403` on Windows. The package was not uploaded. Python 3.12 CI for that branch is marked not run in `release-candidate.md`.
- **Not verified:** live LiteLLM, Ollama, Flagd, Grafana, a Kafka-started review, a chosen license, a git tag.

## Next review

- Interval: 7 days, adjustable.
- Progress: **not started**. Nobody has been scored.
