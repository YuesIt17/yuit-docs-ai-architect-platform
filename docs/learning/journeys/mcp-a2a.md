# Journey: MCP and A2A delegation

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

Optional interop. Default local calls do not go through A2A. ADR-016. Remote flags default off.

## Sequence (A2A)

The supplier-evidence reviewer calls `delegate_supplier_evidence` in `kp/interop/a2a_client.py`.

1. `_trusted_url` reads the configured base. `_assert_card` checks the Agent Card against that origin (`_same_origin`).
2. `_send_once` performs the JSON-RPC send.
3. `_consume` reads task text parts.
4. Denial, timeout, cancel, and replay are covered in `tests/test_phase8_a2a.py`.
5. `cancel_supplier_task` is the cancel path.

The supplier corpus is not the Neo4j retail graph. See `kp/interop/retail_graph.py` only if you are checking that split. The phase 8 evidence says the proof used a MOCK model between local processes. Helm and the Compose interop profile were not part of that proof.

## Sequence (MCP)

`kp/interop/mcp_server.py` exposes a read-only knowledge tool. `mcp_client.py` calls it. Tests: `tests/test_phase8_mcp.py`. The tool stays inside the same authorization story as the agent. A manifest line is not a sandbox.

## State and contracts

A2A task status and artifacts are protocol fields. They are not LangGraph checkpoints and not `agent_runs` rows unless a caller also writes the ledger. Trace attributes go through the existing span helpers. Do not put document text on the span.

## Failure

| Case | Observed in tests | Not claimed |
| --- | --- | --- |
| Untrusted card URL | Client refuses a different origin | A full internet threat model |
| Timeout or cancel | Tests in the phase 8 module | A production SLA |
| Denied tool | Explicit error, not an empty citation list | Live model obedience |

## Exercise

Read `_same_origin` and write one URL pair that should pass and one that should fail. Then compare with the test names in `test_phase8_a2a.py`. Do not start a server.
