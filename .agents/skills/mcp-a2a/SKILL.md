---
name: mcp-a2a
description: >-
  Uses the existing Coraium MCP and A2A adapters for the supplier-evidence
  slice. Use when editing kp/interop or reviewing delegation, Agent Cards, or
  tool denial.
paths:
  - "app/backend/kp/interop/**/*.py"
---

# MCP and A2A

Read ADR-016 and `docs/agent-platform/interop-runbook.md`.

- MCP: `kp/interop/mcp_server.py`, `mcp_client.py`.
- A2A client: `delegate_supplier_evidence` in `kp/interop/a2a_client.py`.
- Tests: `tests/test_phase8_mcp.py`, `tests/test_phase8_a2a.py`.

The supplier graph is not the Neo4j retail graph. Remote flags default off. Protocol tests used a MOCK model. Do not describe live tool-calling as verified.

## Stop

Do not send browser tokens to the A2A peer. Do not make A2A mandatory for in-process calls.
