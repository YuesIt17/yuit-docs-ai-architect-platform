# Phase 14 evidence — engineering intelligence

Date: 2026-12-01. Synthetic repository only. No employer code.

| Gate | Status | What was observed |
| --- | --- | --- |
| E14-01 scoped read | PASS | `../secrets.env` is `traversal_denied`. `secrets.env` is `secret_denied` and the canary value is not in the error. Injection text in `notes/injection.md` is returned as untrusted data |
| E14-02 spec and AutoReview | PASS | ISSUE-14 validates. Labeled cases report 0 false positives and 0 false negatives. The clean case records `assumption_unverified` as uncertainty, not a defect |
| E14-03 approval | PASS on the memory ledger | Self-approval, a mismatched digest, and a second approval after success are rejected. Expiry cancels the run. A new worker sees `waiting_approval` and zero side effects before approval |
| E14-04 patch execution | NOT_IMPLEMENTED | After approval the side-effect payload has `executed: false` and `isolation: NOT_IMPLEMENTED`. `execute_patch` raises. No process is started |
| E14-05 demo | PASS in process | `POST /v1/products/engineering/specs` drafts the spec. There is no deployment step |

Tests: `tests/test_productization.py`.
