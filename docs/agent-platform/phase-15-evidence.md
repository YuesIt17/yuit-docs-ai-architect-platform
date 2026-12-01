# Phase 15 evidence — personal intelligence

Date: 2026-12-01. General wellness and public-page citations. Not a medical device and not a diagnosis service.

| Gate | Status | What was observed |
| --- | --- | --- |
| E15-01 nutrition arithmetic | PASS | Oats 154 kcal plus apple 52 kcal. Peanut butter is excluded. `mystery-bar` stays unknown. `stone` does not become a number. The totals node is a LangGraph graph |
| E15-02 fitness limits | PASS | A seated beginner rest-day plan stays general. Rehabilitation and extreme intensity are redirected |
| E15-03 health evidence | PASS with a limit | Answers cite the WHO, CDC, and NHS URLs in the fixture. Those pages were not re-fetched. A fake PMID returns no citations. Chest-pain text returns emergency guidance and does not use the catalog |
| E15-04 journey | PASS | Associate `adult-alex` receives nutrition and fitness. Health is not included. The transfer keys are the allowlist. Manager and `tenant_id` are denied |
| E15-05 storage and HTTP | PASS in memory | Save without consent is denied. Export is owner-only. Delete and TTL purge remove the row. Guest invoke of nutrition is HTTP 403. Associate invoke returns a kcal estimate |

Profile storage is process memory, not a durable health record. Tests: `tests/test_productization.py`.
