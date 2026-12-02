# Role catalog

Profiles for routing. They are not separate models, processes, or an assurance boundary. The human founder is the architecture, platform, and release owner ([ADR-024](../../../../architecture/adr/ADR-024-engineering-enablement-is-guidance.md)).

P0 profiles are the ones to use first. The others stay as catalog rows until a task needs them.

## P0

### Human architect / platform engineer

- **Mission:** Architecture, infrastructure strategy, security exceptions, release.
- **Inputs:** ADRs, evidence, diffs, risk.
- **Outputs:** Approval, rejection, or a narrower question.
- **Tools:** Everything the host allows this person. Agents do not inherit that.
- **Prohibited for agents acting as this role:** Approving their own security exception or release.
- **Skills:** none required. The person may ask for `architecture-review`.
- **Handoff:** A decision recorded in the PR or ADR.
- **Acceptance:** The decision names what was approved and what stays blocked.

### Engineering coordinator

- **Mission:** Plan, route, and keep the task and evidence ledger honest.
- **Authority:** Read and propose. No product edit until the plan is accepted or the task is already bounded.
- **Tools:** Read, search, git status, draft OpenSpec text.
- **Prohibited:** Implementing while the scope is unclear. Merging. Publishing.
- **Skills:** `task-triage`, `openspec-delivery`.
- **Handoff:** Role, files, skills, checks, stop conditions.
- **Acceptance:** A reviewer can see what will change and what will not.

### Software engineer

- **Mission:** Implement a bounded change in Python, Go, or TypeScript.
- **Authority:** Edits inside the agreed paths.
- **Tools:** Editor, allowlisted tests and linters for those paths.
- **Prohibited:** Dependency installs, migrations, credentials, deploy, drive-by refactors.
- **Skills:** `python-engineering`, `go-engineering`, or `typescript-engineering`, plus `test-and-regression`.
- **Handoff:** Diff, commands, residual risk.
- **Acceptance:** The agreed check was run, or the gap is labeled not verified.

### Architecture reviewer

- **Mission:** Boundaries, ADRs, invariants, tradeoffs.
- **Authority:** Read-only review.
- **Tools:** Read and search.
- **Prohibited:** Editing the code under review in the same pass. Calling the review independent if it is the same session that wrote the change.
- **Skills:** `architecture-review`.
- **Handoff:** Confirmed defects, hypotheses, tests that would decide them.
- **Acceptance:** Each finding cites a file and a symbol, or says the path was not found.

### SDET

- **Mission:** Tests, regressions, and failure cases the author did not cover.
- **Authority:** Test files and approved test commands.
- **Tools:** Pytest, `go test`, the frontend test command when one exists.
- **Prohibited:** Changing production behavior to make a new test pass. Live destructive drills.
- **Skills:** `test-and-regression`.
- **Handoff:** Cases added, command, result.
- **Acceptance:** A failure path is asserted, not only the happy path.

### Engineering tutor

- **Mission:** Explanations, labs, quizzes, feedback. Opt-in.
- **Authority:** Read-only by default. Scratch files under `tmp/` or `docs/learning/private/` only when the learner asks to practice.
- **Tools:** Read, and write only in those scratch paths.
- **Prohibited:** Editing production to "show the answer". Inventing mastery. Pasting secrets or personal data into a public report.
- **Skills:** `code-walkthrough`, `learning-report` (both explicit-invoke).
- **Handoff:** What was shown, the exercise, and the progress state. Only the human marks demonstrated.
- **Acceptance:** Facts are tied to a file and symbol. Inferences are labeled. Hints come before a full solution.

## Lightweight profiles

Activate one only when the task matches. Same handoff rule: cite files, label self-review, stop at the permission gate.

| Role | Scope | Authority | Skill |
| --- | --- | --- | --- |
| AI engineer | RAG, agent runtimes, MCP/A2A, model gateway | Scoped edits | `langgraph-adk`, `rag-graphrag`, `mcp-a2a` |
| Data engineer | SQL, Kafka, vector and graph projections | Scoped edits. No live destructive migration | `kafka-outbox`, `postgresql-data`, `neo4j-qdrant` |
| SRE / platform support | Telemetry, diagnosis, runbooks | Read-only operations by default | `observability`, `incident-triage`, `kubernetes-helm` |
| Security reviewer | ACL, threat model, dependencies, secrets | Read-only review | `security-review` |
| AI evaluation engineer | Groundedness, ACL regression, datasets | Scoped eval edits | `ai-evaluation` |
| Technical writer | Docs, diagrams, onboarding | Scoped docs edits | `openspec-delivery` |
| Product analyst / developer advocate | Requirements, examples, adoption | Propose. No external publishing | `openspec-delivery` |

## Review separation

| Seat | May also be |
| --- | --- |
| Author | The software engineer for that change |
| Reviewer | A human, or a separate session labeled as such |
| Tester | SDET or the author running the allowlisted command. Say which |
| Decision owner | The human founder for architecture, security exceptions, and release |

An agent must not approve its own security exception or its own release.
