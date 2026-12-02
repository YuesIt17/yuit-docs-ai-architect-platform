# Learning maps

Source-grounded notes for reading Coraium. They are not a second architecture. Diagrams and ADRs stay under `architecture/`. Evidence stays under `docs/agent-platform/`.

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

## Start here

| Doc | What it is |
| --- | --- |
| [system-map.md](system-map.md) | Boundaries, planes, entrypoints, deployment modes |
| [code-map.md](code-map.md) | Paths, symbols, tests, ADRs |
| [journeys/](journeys/) | Request traces with failure cases and a short exercise |
| [concepts/README.md](concepts/README.md) | Invariants with a self-check |

The academy (modes, six-week plan, sessions) is `docs/learning/academy/` once Phase 19 is in the tree. Until then, use `/code-walkthrough`.

## Modes

Explain, walkthrough, guided coding, debugging, interview, and assessment are defined for the tutor skill. This folder is the map those modes read. It does not grade anyone.

## Prerequisites

You can read Python, Go, and TypeScript. You do not need to have run the stack. When a page says a live dependency was not verified, that comes from the evidence file it links. This folder does not re-run those gates.

## Paths by experience

| If you already know | Read first |
| --- | --- |
| HTTP APIs | [journeys/ui-bff-api.md](journeys/ui-bff-api.md), then [journeys/chat-graphrag.md](journeys/chat-graphrag.md) |
| Data systems | [journeys/ingestion-and-outbox.md](journeys/ingestion-and-outbox.md), [concepts/README.md](concepts/README.md) |
| Security | [journeys/acl-revoke-and-recovery.md](journeys/acl-revoke-and-recovery.md) |
| Agent frameworks | [journeys/agent-admission-and-runs.md](journeys/agent-admission-and-runs.md), [journeys/mcp-a2a.md](journeys/mcp-a2a.md) |

## Freshness

From the repository root:

```text
python tools/learning/check_refs.py
```

The script checks relative links under `docs/learning`, `docs/agent-platform/engineering`, and `.agents/skills`. It also checks that each `source_commit` marker is an ancestor of `HEAD`. It does not prove the prose still matches the code. Update these maps when a boundary moves. Do not generate a page per symbol.
