# ADR-024: Engineering enablement is repository guidance

## Status

Accepted

## Context

Phases 17–20 ask for roles, skills, a learning map, and operating checklists around the existing Coraium platform. A new orchestrator, sandbox service, or tutor runtime would duplicate Cursor, OpenSpec, CI, and the runbooks that already exist. The human founder remains the owner of architecture, platform engineering, security exceptions, and release.

Cursor 3.8 documents project skills in `.agents/skills/` and `.cursor/skills/`. This repository had rules and `AGENTS.md`, and no project skills.

## Decision

Keep enablement as Markdown plus the existing host (Cursor, git, CI). Use one skill catalog at `.agents/skills/<name>/SKILL.md`. Do not copy those skills into `.cursor/skills/`. Do not add a runtime agent, scheduler, or sandbox to enforce roles.

`AGENTS.md` stays the canonical project instruction. Skill text cannot widen permissions. Markdown is guidance. Privileged actions stay with the human.

## Consequences

Role names are profiles for routing work, not separate processes or an independent review. A second prompt to the same model is self-review. Live gates that earlier evidence marks BLOCKED or NOT_VERIFIED stay that way until someone re-runs them. Learning answers and progress stay out of git by default.
