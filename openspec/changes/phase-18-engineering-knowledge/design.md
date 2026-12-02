# Design: Phase 18

Maps cite paths and symbols at commit `1cf77d982948ec567884aab0387120e718d4a184`. They link to ADRs and evidence instead of restating every BLOCKED row as a new result.

`tools/learning/check_refs.py` checks relative links and that `source_commit` markers are ancestors of `HEAD`. It is a local command, not a CI job and not a claim that sentences match code.

Journeys included: chat/GraphRAG, admission plus durable runs, MCP/A2A, ingestion and outbox, ACL revoke and recovery, UI to BFF to API. Product slices stay in the phase 13–16 evidence. They are not redrawn here.

## Non-goals

Generated docs, a second C4 set, and line-number citations that rot.
