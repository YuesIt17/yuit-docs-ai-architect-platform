# Proposal: Phase 8 interoperability and platform adoption

## Problem

A second product team cannot yet add a bounded agent that calls a remote read-only tool, or that delegates one evidence lookup to a separately running runtime, without inventing a framework-specific API.

## User

Platform maintainers and portfolio reviewers who need a reproducible MCP and A2A slice with denial, timeout, and cancellation behavior.

## Boundaries

- One MCP tool, `lookup_knowledge`, over Streamable HTTP. Default off.
- One A2A 1.0 JSON-RPC task from the ADK supplier reviewer to the LangGraph supplier-evidence process. Default off.
- Synthetic fixtures only. The public chat and agent response schema stays the existing `ChatResponse`.
- AG-UI stays deferred. No second event contract.

## Non-goals

Production identity, multi-tenancy, Helm release, live model tool-calling, Neo4j GraphRAG replacement, automatic external writes, and a general multi-agent planner.

## Alternatives considered

| Option | Why not |
| --- | --- |
| MCP stdio | Cannot present a per-request bearer distinct from the parent process |
| Follow URLs advertised in the Agent Card | The card is discovery metadata, not a trust decision |
| New public route per framework | Onboarding must keep the existing invoke contract |

## Acceptance (summary)

AC01–AC12 in the Phase 8 brief: baseline, real MCP, independent processes, real A2A, negatives, telemetry, eval regression, onboarding docs, a local timing sample or an explicit block, and documentation aligned with evidence.
