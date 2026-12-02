---
name: ai-evaluation
description: >-
  Runs or extends the existing Coraium eval gate for groundedness and ACL
  leaks. Use when editing eval cases, retrieval, or the answer path. Do not
  treat a mock judge as a live model score.
paths:
  - "app/backend/evals/**/*.py"
  - "app/backend/tests/test_evals.py"
---

# AI evaluation

Gate: `python -m evals.run_eval --report eval-report.json` from `app/backend`, as in `AGENTS.md`. Procedure notes: `docs/quality/evaluation.md`.

Deterministic golden cases and ACL leak checks are the gate. Optional LLM-as-judge wiring is not a recorded live score unless the evidence file contains one.

Feedback capture and redaction: `app/backend/evals/feedback/`. Do not copy raw prompts into a public dataset.

## Stop

Do not lower the ACL assertion to make the gate pass. Do not call an external judge without human approval. A mock URI result stays labeled mock.
