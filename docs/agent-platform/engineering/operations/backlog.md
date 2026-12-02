# Maintenance backlog

Items already stated in evidence or ADRs. Owner is the human founder unless a row says otherwise. Priority is a reading order, not a promise. Nothing here was scheduled or filed on GitHub by this change.

| Item | Priority | Evidence | Next action | Acceptance |
| --- | --- | --- | --- | --- |
| License not chosen | P0 for any publish | ADR-023, `release-candidate.md` | Owner picks a license or explicitly defers again | A `LICENSE` file the owner committed, or a newer ADR that still defers |
| Live LiteLLM, Ollama, Flagd, Grafana | P1 | Phase 4 evidence and `release-candidate.md` | Re-run only when Docker and the models are available. Record a new evidence file | A command log that replaces the BLOCKED row, or the row left BLOCKED |
| vLLM GPU runtime | P2 | README and the defense deck | Do not mark done | A run on a GPU, or the status left not verified |
| Phase 6 Compose restart drill | P1 | `phase-6-evidence.md` | Finish or re-record the drill | The evidence file describes a finished restart or a new blocker |
| Kafka-started supplier review | P2 | Phase 11 and 12 evidence | Do not claim the in-process trigger was a broker | A log that shows the broker path, or the gap left open |
| Patch execution | P2 | ADR-022 | Leave `NOT_IMPLEMENTED` until isolation is proven | A test that shows the sandbox, or the status unchanged |
| Learning maps drift | P2 | `source_commit` on `docs/learning` | Re-read maps when graph, streaming, or BFF boundaries change. Run `tools/learning/check_refs.py` | Links pass and the commit marker is updated when the prose changes |
| Local `main` was behind `origin/main` on 2026-12-02 | P2 | This branch was cut from `1cf77d9`. Local `main` stayed at `90ac4ec` | The human fast-forwards their checkout if they want it | `main` matches origin, done by the human. This branch does not do it |

Next action for the whole list: the founder picks one row. An agent does not start it from this table.
