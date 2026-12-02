---
name: security-review
description: >-
  Reviews Coraium ACL, auth, secrets, and dependency diffs in read-only mode.
  Use for a security pass, an ACL change, or a lockfile review. Does not approve
  exceptions or releases.
---

# Security review

Read-only. Label self-review when the same session wrote the change.

## Procedure

1. ACL: `can_access` in `kp/security/rbac.py`. Streaming fence: `authorize_streaming_read`. Cache: `_authorize_cached_sources`. Revoke: `KnowledgeStream.revoke_document` requires `compliance_officer`.
2. BFF: session cookie `__Host-kp_session`, `Authenticate`, CSRF on state-changing methods, proxy strips browser `Authorization`.
3. Secrets: no real credentials in the diff. Demo chart passwords stay identified as local demo values. The engineering fixture `secrets.env` is a canary. `SecretDenied` must still refuse it.
4. Dependencies: name the locked version. Do not declare a CVE without a current identifier.

## Artifacts

Confirmed issues, hypotheses, and the test that covers each. Do not approve an exception.

## Stop

Do not print secret values. Do not disable a guard to reproduce a leak. Do not merge.
