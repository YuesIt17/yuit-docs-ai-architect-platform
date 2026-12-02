# Skill catalog

Canonical files: `.agents/skills/<name>/SKILL.md`. Cursor Agents Window also scans `.cursor/skills/`. This repo does not put copies there.

| Skill | When | Invoke |
| --- | --- | --- |
| `task-triage` | A new task needs a role, a file list, and a stop | `/task-triage` |
| `openspec-delivery` | A cross-component or policy change needs proposal, design, tasks | `/openspec-delivery` |
| `architecture-review` | Boundaries, ADRs, invariants | `/architecture-review` |
| `python-engineering` | Editing `app/backend` Python | `/python-engineering` |
| `go-engineering` | Editing `app/bff` Go | `/go-engineering` |
| `typescript-engineering` | Editing the React client | `/typescript-engineering` |
| `test-and-regression` | Designing or running tests | `/test-and-regression` |
| `autoreview` | Synthetic spec review, or a reminder that self-review is not independent | `/autoreview` |
| `code-walkthrough` | Opt-in tutoring on real code | `/code-walkthrough` |
| `learning-report` | Opt-in note after a meaningful change | `/learning-report` |

Reference skills, only where this repo has the code:

| Skill | Anchor |
| --- | --- |
| `langgraph-adk` | `kp/agent/graph.py`, `kp/agents/adk/` |
| `rag-graphrag` | Graph retrieve, Qdrant, Neo4j |
| `mcp-a2a` | `kp/interop/` |
| `kafka-outbox` | `kp/streaming/relay.py` |
| `postgresql-data` | Run ledger and streaming schema |
| `neo4j-qdrant` | Store adapters |
| `kubernetes-helm` | `app/infra/helm/knowledge-platform/` |
| `observability` | `kp/observability/`, BFF `internal/obs` |
| `security-review` | `kp/security/rbac.py`, BFF auth |
| `ai-evaluation` | `app/backend/evals/` |
| `incident-triage` | Existing ops and streaming runbooks |

Procedure, stop conditions, and examples are inside each `SKILL.md`. Do not copy them into `AGENTS.md`.
