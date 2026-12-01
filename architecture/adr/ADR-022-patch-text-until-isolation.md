# ADR-022: Engineering patches stay text until isolation is proven

## Status

Accepted

## Context

The synthetic SDLC flow can propose a diff after a human approves the spec digest. A container is not proof of process, network, and filesystem isolation.

## Decision

`propose_synthetic_patch` records `executed: false` and `isolation: NOT_IMPLEMENTED`. `execute_patch` raises and does not start a process, call a shell, or push git. The response is patch text for a person to review.

## Consequences

E14-04 stays `NOT_IMPLEMENTED` until a later change proves isolation and records that proof. Approval of the text is not permission to run it.
