# Session 03 — BFF session and a stripped header

30–45 minutes. Modes: debugging, then one interview question. Go code. Do not change the module.

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

## Recall (5 min)

From session 01, which header does `send` in `client.ts` set when `demoRole` is set, and which header does it set on a POST when `demoRole` is null?

## Debugging (10 + 15 min)

**Symptom.** The UI is in OIDC mode. `POST /api/v1/chat` returns HTTP 401 and the body says `Not signed in`. Demo mode with a role bearer is not this symptom.

Write a hypothesis before you open Go. Rank two causes:

- The cookie was not sent.
- The API rejected the role.

Then read, in order:

1. `app/bff/internal/server/server.go`, `PublicHandler`. See which routes call `Authenticate` and which do not.
2. `app/bff/internal/auth/auth.go`, `Authenticate` and `writeSessionError`.
3. `sessionID` in the same file.

The 401 text `Not signed in` is written when the session id is missing, or when the store returns `ErrNotFound` or `ErrSessionEnded`. A document ACL denial does not use that string. It comes from the API, after the proxy. If your hypothesis was "the API rejected the role", say what evidence would have supported it and why this body does not.

**Do not** call a live login or print a cookie to confirm. The source and `server_test.go` are enough. If a test name does not match the symptom, say the test was not found rather than guessing a pass.

Recovery stays a proposal: sign in again so `Callback` stores a new session. Do not delete Redis keys.

## Interview (5 min)

One question. Answer out loud or in the private notes before you read the note under it.

Why does `strippedRequestHeaders` in `app/bff/internal/proxy/proxy.go` include `Authorization` if the API needs a bearer token?

<details>
<summary>After you answer</summary>

The browser must not choose the API token. `Authenticate` puts the session's token on the context. The proxy sets `Authorization` itself and drops the inbound one, along with `Cookie`. A client-supplied bearer would skip the session. Tradeoff: every API call now depends on the BFF session store. A store outage becomes 401 even when the API is healthy (`session_unavailable` is a different path in `writeSessionError`). Follow-up: why is `GET /api/v1/auth/mode` registered without `Authenticate`?
</details>

## Teach-back

State the difference between this 401 and an ACL denial in one sentence. Mark the topic `practiced` in the private progress file. Leave `demonstrated` until you can do that without this page open.
