# Journey: UI, BFF, and API

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

Implemented for chat. Product screens call `postProduct` in the same client. The BFF is optional in the sense of ADR-010: demo auth can talk to the API directly. The OIDC path is the BFF.

## Sequence (OIDC)

1. `getAuthMode` fetches `{API_BASE}/v1/auth/mode`. `API_BASE` defaults to `/api`. `PublicHandler` proxies `GET /api/v1/auth/mode` without a session so the UI can choose a login button.
2. `login` sends the browser to `GET /auth/login`. The callback verifies the ID token and stores a server-side session (`auth.go`). The cookie name is `__Host-kp_session`.
3. `getMe` reads `/auth/me` and keeps `csrf_token` in memory.
4. `chat` POSTs `/api/v1/chat` with `credentials: "same-origin"` and `X-CSRF-Token` on state-changing methods when not in demo mode.
5. `Authenticate` rejects a missing session with HTTP 401. CSRF failures are also rejected. The proxy strips browser `Authorization` and `Cookie`, then sets the API bearer from the session (`proxy.go`).
6. The API sees `/v1/chat` because the `/api` prefix is the BFF's. `Allowed` is an allowlist. `/metrics` and `/docs` are not forwarded.

## Sequence (demo)

`setDemoRole` stores a `RoleKey`. `send` sets `Authorization: Bearer <role>` and does not attach the CSRF header. That bearer is the demo principal, not an OIDC access token. Do not use a real token in that header in demos.

## Contracts

`chatStream` parses SSE `event: meta` and `event: final`. `final` is cast to `ChatResponse`. There is no typed discriminant in the parser. A lab for that gap is in the academy session on TypeScript, when that session is present.

## Failure

| Case | Behavior | Tests |
| --- | --- | --- |
| No session on `/api/` | 401 `Not signed in` | `app/bff/internal/server/server_test.go` |
| Session store miss | `errors.Is` against `ErrNotFound` or `ErrSessionEnded`, cookie cleared | `store_test.go` and `writeSessionError` |
| Proxy context cancel | `errors.Is(err, context.Canceled)` in the proxy | Read `proxy.go` before claiming a retry |
| API ACL denial | Response still flows back through the proxy. The BFF does not re-check document ACL | API tests, not the BFF |

Write timeouts on the public listener are cleared for the proxy so a stream can outlive `WriteTimeout`. That comment is on `server.go`. It is a code comment, not a load-test result.

## Exercise

From `client.ts`, list the headers `send` sets in demo mode and in OIDC mode. Then name the one header `strippedRequestHeaders` removes so the browser cannot supply it. Confirm in `proxy.go`.
