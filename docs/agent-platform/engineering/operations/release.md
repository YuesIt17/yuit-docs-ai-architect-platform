# Release checklist

The human founder is the only release owner. An agent must not tag, publish, deploy, or merge on its own. [ADR-024](../../../../architecture/adr/ADR-024-engineering-enablement-is-guidance.md). [ADR-023](../../../../architecture/adr/ADR-023-license-requires-owner.md).

Use [release-candidate.md](../../release-candidate.md) for the unpublished client. This page is the gate around it.

## Before anyone talks about a tag

1. The branch is the one the human named. `main` is not edited directly.
2. Allowlisted tests for the diff have a recorded command and result, or an explicit not verified. Do not copy an older PASS forward if the code moved.
3. Rows marked BLOCKED or NOT_VERIFIED in phase evidence stay that way until a new run says otherwise. Phase 4 live Compose, vLLM GPU, live model tool-calling, and the unfinished Phase 6 restart drill are examples. Read the files. Do not promote them here.
4. Migrations: name the up and down scripts. Do not apply them as part of writing this checklist.
5. Artifacts: the Python package under `sdk/python` was not uploaded (phase 16). Do not upload it from a docs change.
6. License file is absent until the owner adds it.
7. Rollback is revert the commit or disable the flag (`STREAMING_KNOWLEDGE` defaults off). Say which applies to this change.

## Seats

| Seat | Who |
| --- | --- |
| Author | The person or session that wrote the change |
| Reviewer | A human, or a separate session labeled as such |
| Tester | Whoever ran the command. Name them |
| Decision | The human founder |

The authoring agent does not occupy the decision seat.

## Acceptance

A release note that lists what ran, what did not, and the human's explicit yes. Without that yes, the state is "not released".
