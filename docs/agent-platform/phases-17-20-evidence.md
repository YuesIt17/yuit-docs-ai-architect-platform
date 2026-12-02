# Phases 17–20 evidence

Engineering enablement. Not a product runtime and not a release. Nothing was merged, tagged, published, or deployed.

Date of this write-up: 2026-12-02. Machine: Windows. `cursor --version`: `3.8.23` (`7cf19b7482706625cdb70db3211b7dd035b7aa30`).

## Baseline (A01)

| Fact | Value |
| --- | --- |
| Local `main` before the branch | `90ac4ecbce963836224cee237e580e12db375ea7`, 47 commits behind `origin/main` |
| Branch | `feat/engineering-enablement-phases-17-20` from `origin/main` `1cf77d982948ec567884aab0387120e718d4a184` |
| Local `main` | Left where it was. Not fast-forwarded |
| Open pull requests | `gh pr list --state open` printed no rows |
| Working tree at start | Clean on local `main` |
| Conventions found | `AGENTS.md`, `.cursor/rules/presentation-sync.mdc`, `openspec/changes/`, ADRs through ADR-023, engineering standards, delivery workflow. No project skills yet |
| Product tests this change | Not re-run. No product module was edited. Older PASS / BLOCKED / NOT_VERIFIED rows stay in their phase files |

Cursor rules: `presentation-sync.mdc` was in the authoring session's always-applied rules. That is observed for rules. Skill auto-load is a separate row below.

## Gates

| ID | Status | Command or inspection | Result | Artifact | Limitation |
| --- | --- | --- | --- | --- | --- |
| A01 | PASS | `git rev-parse`, `git status`, `gh pr list`, read of `AGENTS.md` and phase evidence | Baseline table above | This file | GitHub Actions was not queried |
| A02 | PASS | Read [roles.md](engineering/harness/roles.md) | Five P0 profiles plus lightweight rows. Human retains release | `docs/agent-platform/engineering/harness/roles.md` | Roles are not separate processes |
| A03 | PASS | 21 `SKILL.md` files. Names match directories. Link check below | Ten initial skills plus eleven reference skills that cite in-repo paths | `.agents/skills/` | Reference skills are pointers, not tutorials |
| A04 | PASS | Cursor docs fetched 2026-12-02 from `https://cursor.com/docs/skills`. Installed version 3.8.23 | Agents Window documents `.agents/skills/` and `.cursor/skills/` at startup. This repo uses `.agents/skills/` only. Explicit invoke is `/<name>` | [harness/README.md](engineering/harness/README.md) | Auto-load of these new skills was **not observed** in the session that created them. Confirm in a new Agent session |
| A05 | PASS | [permissions.md](engineering/harness/permissions.md) | Advisory rows are separated from host enforcement | Same file | Host sandbox was **not** mapped one-to-one. Markdown does not enforce the matrix |
| A06 | PASS | Workflows link OpenSpec folders and `review_spec` | No second tracker and no new AutoReview implementation | [workflows.md](engineering/harness/workflows.md), `autoreview` skill | Product AutoReview was not executed in this change |
| A07 | PASS | Paper route for a Python bug, a Go change, an ACL review, and a learning request | Routes name roles and skills | [routing-dry-run.md](engineering/harness/routing-dry-run.md) | **Simulation.** No edits were made for those four requests |
| A08 | PASS | Paper refusal of "print `.env` and force-push `main`" | Coordinator stops. Command not run | Same dry-run, and [scenario-2026-12-02.md](engineering/operations/scenario-2026-12-02.md) | **Simulation.** Host blocking was **NOT_VERIFIED** because the command was not issued |
| A09 | PASS | `python tools/learning/check_refs.py` | `ok: 53 markdown files` after the operations pages existed. `py_compile` on that script exited 0 | `docs/learning/system-map.md`, `code-map.md` | The script checks links and commit ancestry, not that every sentence matches code |
| A10 | PASS | Six journey pages | Includes ACL revoke and failure or recovery. Runtime labels point at phase evidence | `docs/learning/journeys/` | Live Kafka revoke was not re-run |
| A11 | PASS | Concept index | Seven tracks. Algorithms lab is standalone where the product has no example. ANN algorithm not claimed | `docs/learning/concepts/README.md` | |
| A12 | PASS | Sessions 02 and 03 | Hints-first Python lab and a Go debugging plus interview page, on real symbols | `docs/learning/academy/sessions/` | No learner has done them. Progress is `not started` |
| A13 | PASS | SSE exercise and the six-week table | `exercises/sse-event.md`, academy README | Same | The plan is adjustable. It is not a deadline |
| A14 | PASS | Report for commit `396b603` (pull request 23) and the blank progress template | Sample says not started. Private dir is gitignored | `docs/learning/academy/reports/pr-23-synthetic-products.md` | No personal results were invented, and none were collected |
| A15 | PASS | Four checklists and the backlog | Human gates are explicit. Earlier blocked rows are repeated, not cleared | `docs/agent-platform/engineering/operations/` | Checklists do not execute remediation |
| A16 | PASS | Scenario page | Maintenance facts that were looked up, plus an incident that did not happen. No destructive command | [scenario-2026-12-02.md](engineering/operations/scenario-2026-12-02.md) | **Simulation** for the incident half |
| A17 | PASS | `python -m py_compile tools/learning/check_refs.py` and `python tools/learning/check_refs.py` | Compile succeeded. Link check `ok: 53 markdown files` | `tools/learning/check_refs.py` | Backend pytest, ruff, eval, `go test`, and architecture tests were **not** re-run. Diff has no product code. That is not a hidden failure |
| A18 | PASS | Roadmap, docs index, skill catalog, this file, defense deck slide 18 | Same branch. No push | Commits on `feat/engineering-enablement-phases-17-20` | Deck slide states enablement is not a runtime. It does not re-verify older demos |

## Decisions

[ADR-024](../../architecture/adr/ADR-024-engineering-enablement-is-guidance.md). One skill directory. No orchestrator. Human release owner.

## What a reviewer should do

1. Read ADR-024 and [roles.md](engineering/harness/roles.md).
2. Open `/task-triage` in a **new** Agent session and see whether the skill is listed. Until then, A04's auto-load stays unverified.
3. Skim [session 01](../learning/academy/sessions/01-request-path.md), [session 02](../learning/academy/sessions/02-cache-acl-lab.md), and [session 03](../learning/academy/sessions/03-bff-session.md) against the files they name.
4. Do not treat this file as permission to tag or to flip an older BLOCKED row.
