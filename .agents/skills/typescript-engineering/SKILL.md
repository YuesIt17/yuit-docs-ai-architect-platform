---
name: typescript-engineering
description: >-
  Implements bounded TypeScript and React changes in the Coraium frontend using
  the existing API client and explicit loading and error states. Use when editing
  app/frontend or the browser chat contract.
paths:
  - "app/frontend/**/*.ts"
  - "app/frontend/**/*.tsx"
---

# TypeScript engineering

The UI talks to the BFF under `/api`, not to the Python process directly. Client: `app/frontend/src/api/client.ts`.

## Procedure

1. Extend the types already in `client.ts` (`RoleKey`, `ChatResponse`, `AuthMode`) instead of adding a second client.
2. Keep SSE handling in `chatStream`. Events observed there are `meta` and `final`.
3. Represent loading, error, and success in the page that calls the client. Do not add a new state library.
4. The repo does not yet have a frontend test runner in CI. Do not claim component tests passed if none exist. Say not verified.

## Verify

`npm` install needs human approval. If `node_modules` is already present, run the script the frontend `package.json` already defines for typecheck or lint, and record it.

## Stop

Do not put tokens in `localStorage`. Demo role helpers stay labeled as demo.

## Example

`/typescript-engineering` when adding a field the chat API already returns. Update `ChatResponse` and the page that renders it. Check `ChatPage.tsx`.
