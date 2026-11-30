# Durable / tamper-evident audit design (Phase 7)

**Status:** design deliverable. This is **not** a claim of tamper-proof storage, GDPR/HDS/ISO/SOC2 certification, or a shipped general audit subsystem.

## What exists today

| Surface | Durability | Notes |
| --- | --- | --- |
| Chat / invoke audit rows | In-memory (`store.audit`) by default | Lost on process restart |
| Durable agent runs | PostgreSQL schema `agent_platform` | `agent_runs`, `agent_run_events`, `agent_run_side_effects`, `agent_run_audit` ([ADR-015](../../architecture/adr/ADR-015-durable-agent-runs-and-approval.md)) |

## Target event schema (ledger-aligned)

Build on existing run audit rather than a second database:

| Field | Purpose |
| --- | --- |
| `event_id` | Unique append-only id |
| `run_id` / `request_id` | Correlation |
| `actor_user_id` / `actor_role` | Who acted |
| `action` | `create` / `propose` / `approve` / `commit` / `fail` / … |
| `decision` | `allow` / `deny` |
| `action_digest` | Binding to approved payload |
| `prev_hash` / `row_hash` | Optional hash chain for integrity verification |
| `created_at` | Trusted clock best-effort |

## Controls

- **Append-only permissions:** DB role for the API/worker may `INSERT` into audit/event tables; no `UPDATE`/`DELETE` in application paths. Admin break-glass is an out-of-band procedure with logging.
- **Actor/action binding:** approvals already bind actor, digest, and manifest version; keep that invariant for any new event types.
- **Integrity verification:** periodic job recomputes `row_hash` over canonical JSON; mismatches alert. Hash chains deter silent edits; they do not stop a privileged DBA with volume access.
- **Retention / deletion:** define TTL per classification; soft-delete chat audit is insufficient for regulated claims. Run ledger retention must preserve unique side-effect keys or tombstone them explicitly.
- **Threat model:** compromised app credentials, malicious insider with SQL, clock skew, log injection. Out of scope for this slice: HSM-backed signing, WORM object lock, legal hold workflows.

## Migration strategy

1. Keep chat audit in-memory until a justified product need.
2. Add nullable `prev_hash`/`row_hash` columns to `agent_run_audit` in a forward migration with backfill = empty for historical rows.
3. Verify with read-only checker before enabling alert mode.
4. Do **not** rewrite historical digests.

## Explicit non-claims

Not tamper-proof. Not a compliance certification. Not a replacement for identity provider audit logs.
