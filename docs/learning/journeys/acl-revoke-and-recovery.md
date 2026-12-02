# Journey: ACL, revoke, and recovery

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

Authorization is checked more than once. A cache or a projection can be stale. The read has to notice.

## Checks that exist in code

| Check | Symbol | What it uses |
| --- | --- | --- |
| Clearance | `can_access` | Principal role, document classification, `allowed_roles` |
| Chat cache | `_authorize_cached_sources` | Live document metadata. Missing or forbidden source becomes a miss |
| Output | `output_guard` | Runs on cache hits too |
| Streaming read | `authorize_streaming_read` | Head exists, status `published`, projection version equals head version, then `can_access` |
| Streaming cache | `VersionedCache.get` | Misses when the head is not published or the version differs |
| Revoke | `KnowledgeStream.revoke_document` | Caller role must be `compliance_officer`, else `StreamingDenied` |

Phase 9 AC12: revoke is denied to other roles. A read stays denied until the consumer has caught up, and stays denied after it has, for a revoked head. That was an in-process test. AC9 also denies a guest and a version mismatch.

Chat ACL and streaming ACL are different doors. Turning the streaming flag off does not disable `can_access` on the chat path.

## Recovery

Revoke publishes an event (`publish_revoke`) and revokes supplier links at that version (`revoke_links_for_document`). The consumer applies it like any other event. Until `handle_one` commits, `authorize_streaming_read` should fail the version or status check. That lag is the failure mode. Recover by letting the consumer drain. Do not delete projection rows by hand to "fix" a lagging read.

If a poison event is quarantined, `rollback_quarantine` removes that quarantine row. It is not a document restore. Phase 9 AC13 covers quarantine of a bad schema version in process.

The run-ledger side-effect row is a different recovery story. Do not use it to undo a document revoke.

## What was not verified here

This page does not claim a live Kafka revoke drill. Phase 9's first Postgres and broker rows were BLOCKED. Later notes may record a broker start. Those notes are the evidence. This journey only points at them.

## Exercise

Pick a guest principal and a document with a non-public classification. Trace `authorize_streaming_read` and say which boolean fails first if the head is published and the version matches. Then change one assumption (version lag) and say which clause fails instead. Check against `fence.py`.
