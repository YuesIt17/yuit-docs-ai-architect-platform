# Personal engineering academy

Opt-in. Ask with `/code-walkthrough` or `/learning-report`. The tutor explains in Russian or English when you ask. These pages stay English. Technical terms stay in English. Interview practice is in English.

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

You already write software. A session starts with a short diagnostic, then one vertical slice. Nothing here is a deadline or a mastery claim. States are `not started`, `explained`, `practiced`, `demonstrated`, and `revisit`. Only you move a topic to `demonstrated`, after you teach it back or complete the exercise without the solution open.

Suggested recall is 1, 3, 7, and 14 days. Change the interval if you want. There is no scheduler.

## Session shape (30–45 minutes)

| Minutes | Activity |
| --- | --- |
| 5 | Recall the previous invariant without opening the file |
| 10 | Walk one symbol |
| 15–20 | Hands-on, hints before any solution |
| 5 | Teach-back in your own words |

Scratch files go in `tmp/learning/` or in `docs/learning/private/` after you copy [progress-template.md](progress-template.md). That private directory is gitignored. Do not put your answers in the public pages.

## Modes

Defined on the `code-walkthrough` skill: explain, walkthrough, guided coding, debugging, interview, assessment.

## First sessions

Do these in order unless the diagnostic says otherwise.

| Session | Mode | Code |
| --- | --- | --- |
| [01 Request path](sessions/01-request-path.md) | Explain, then walkthrough | `client.ts` `chat`, `ChatService.handle`, `KnowledgeAgent._build` |
| [02 Cache ACL](sessions/02-cache-acl-lab.md) | Guided coding | `ChatService._authorize_cached_sources`, `can_access` |
| [03 BFF session](sessions/03-bff-session.md) | Debugging, then one interview question | `Authenticate`, `strippedRequestHeaders` |

TypeScript exercise (week 5, or sooner if you want): [sse-event.md](exercises/sse-event.md).

## Six-week plan

Adjust the order. Skip a week you can already teach back.

| Week | Slice | Anchor | Done when |
| --- | --- | --- | --- |
| 1 | Request path | Session 01 | You can draw the graph edges from memory and name one you got wrong |
| 2 | Python runtime | Session 02 | Your scratch function matches the three cases before you open the body of `_authorize_cached_sources` |
| 3 | Durable runs and streaming ACL | [agent-admission-and-runs](../journeys/agent-admission-and-runs.md), [acl-revoke-and-recovery](../journeys/acl-revoke-and-recovery.md) | You can list `TRANSITIONS` and say why a revoke read stays empty |
| 4 | Go BFF | Session 03 | You can explain the 401 and why the browser bearer is stripped |
| 5 | Frontend contract | [sse-event.md](exercises/sse-event.md) | A scratch union distinguishes `meta` and `final` without `any` |
| 6 | Evidence | `docs/agent-platform/phase-9-evidence.md` and `release-candidate.md` | You can point at one PASS row and one BLOCKED or not-verified row without upgrading either |

## Reports

Public blank: [learning-report-template.md](learning-report-template.md).

Sample from a real change, with no learner score: [reports/pr-23-synthetic-products.md](reports/pr-23-synthetic-products.md). Commit `396b603`. Pull request 23.

Progress blank: [progress-template.md](progress-template.md).
