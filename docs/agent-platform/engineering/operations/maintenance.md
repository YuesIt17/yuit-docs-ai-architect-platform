# Maintenance checklist

On demand. There is no cron in this repo. An agent may read CI status and open pull requests only when the human has authorized that network access. Otherwise write "not queried".

## Daily or when asked

1. `git status` and `git rev-parse --abbrev-ref HEAD`. Do not commit to `main`.
2. Open pull requests. On 2026-12-02, `gh pr list --state open` printed no rows from this machine. Re-query before you repeat that sentence.
3. CI for the branch. If you did not open the Actions page, say not queried. Do not invent a green check.
4. Known blockers in [backlog.md](backlog.md). Do not clear a BLOCKED row because time passed.
5. Flaky tests: only if a log you have shows a retry or a skip that sometimes passes. Do not label a skip as flaky.
6. Logs: read what the human already collected. Do not attach to a cluster.

## Weekly or when asked

1. [dependency-review.md](dependency-review.md). No upgrade in the same pass.
2. Eval gate: record the last command in `docs/quality/evaluation.md` or the latest evidence file. Re-run only with approval. A mock pass is not a live judge score.
3. Architecture drift: if `kp/agent/graph.py` or the Helm chart changed, the diagrams workflow must be considered. See `docs/infra/diagrams/DIAGRAMS.md`.
4. Stale learning maps: `python tools/learning/check_refs.py`. A clean link check does not mean the prose matches new code. If `source_commit` is an old ancestor, say the map may be stale.
5. Reliability: read [ops-runbook.md](../../ops-runbook.md) and the newest phase evidence. Note open drills (Phase 6 Compose restart did not finish in that write-up).

## Report shape

Evidence you saw, evidence you did not collect, and one next action for the human. No remediation attached.
