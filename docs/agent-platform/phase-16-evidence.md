# Phase 16 evidence — open source and adoption

Date: 2026-12-01. Nothing was tagged, published, or posted.

| Gate | Status | What was observed |
| --- | --- | --- |
| E16-01 rights and secrets | PASS as an inventory, license DEFERRED | No `LICENSE` file. No `AKIA` key or private-key block was found. `app/backend/kp/products/engineering/fixture_repo/secrets.env` is a synthetic canary (`EXAMPLESECRETVALUE`) and the reader refuses to return it. Owner must choose a license. History was not rewritten |
| E16-02 quickstart | PASS in process on Windows | `scripts/product_quickstart.py` printed `allowed=200 denied=403 seconds=0.722`. A fresh Linux clone was not run |
| E16-03 SDK | PASS against the in-process API | Discovery, invoke, guest denial, idempotent create (`202` then `200`, same `run_id`), run read, SSE parser, and reconnect-as-new-invoke. Timeout and `Authorization` text are redacted. The package was not uploaded |
| E16-04 onboarding example | PASS | `inventory-hint` uses the existing invoke response keys. Guest is HTTP 403 |
| E16-05 release docs | DRAFT | `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, and issue/PR templates exist. [release-candidate.md](./release-candidate.md) does not authorize a tag |

Tests: `tests/test_phase16_sdk.py`.
