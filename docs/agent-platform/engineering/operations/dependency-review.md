# Dependency and security review

Read-only until the human accepts a bump. No automatic upgrade. No CVE sentence without a current identifier and the version locked in this tree.

## Steps

1. Diff `app/backend/uv.lock`, `app/bff/go.mod`, and the frontend lockfile if one is in the change.
2. Read the upstream changelog for that version. Quote the version. Do not paraphrase a vulnerability you did not look up.
3. Run `/security-review` for ACL, auth, and accidental secrets in the same diff.
4. The engineering fixture `app/backend/kp/products/engineering/fixture_repo/secrets.env` is a synthetic canary. Confirm the reader still refuses it if the diff touches `files.py`.
5. License: ADR-023. Do not add `LICENSE` in a dependency PR.

## Human gate

The founder decides whether to bump, whether a finding is an exception, and whether to file it. An agent does not merge that PR and does not approve the exception.

## Acceptance

The review names versions, files, and what was not checked (no scanner run, no live advisory lookup). "Clean" is allowed only after a tool you name has exited 0 in this session.
