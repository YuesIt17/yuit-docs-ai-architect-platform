---
name: go-engineering
description: >-
  Implements bounded Go changes in the Coraium BFF using context timeouts,
  wrapped errors, and race tests. Use when editing app/bff or reviewing BFF
  auth, session, or proxy behavior.
paths:
  - "app/bff/**/*.go"
---

# Go engineering

The BFF is the browser session boundary. See `app/bff/README.md` and ADR-010.

## Procedure

1. Read `PublicHandler` in `app/bff/internal/server/server.go` before adding a route.
2. Pass `context.Context`. Set a timeout at the edge. `Authenticate` in `internal/auth/auth.go` requires a session before `/api/`.
3. Wrap errors with `%w`. Compare with `errors.Is`, as `internal/session/store.go` does.
4. Do not log cookies, bearer tokens, or CSRF secrets.
5. The proxy strips `Authorization` and `Cookie` from the browser and sets its own bearer (`internal/proxy/proxy.go`).

## Verify

From `app/bff`: `go test -race ./...` and `go vet ./...`. `golangci-lint` when it is already installed. Do not `go get` new modules without approval.

## Stop

Do not invent extra goroutines. Channels in this module are not a general concurrency tutorial. If a change needs a goroutine, name the owner and how it stops.

## Example

`/go-engineering` for a proxy header change. Include a test beside `server_test.go` or `store_test.go`. Human approval is required because this is auth.
