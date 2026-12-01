# ADR-023: No license change without the repository owner

## Status

Accepted

## Context

The repository has no `LICENSE` file. Phases 13–16 add product code, a Python client, and contribution docs. Choosing Apache-2.0, MIT, or another license is a rights decision, not an implementation detail.

## Decision

Do not add a `LICENSE` file in this change. Do not publish packages or tag a release. The owner chooses the license and any contributor agreement.

## Consequences

The release checklist in `docs/agent-platform/release-candidate.md` stays blocked on that decision. Contribution docs tell people the license is not chosen yet.
