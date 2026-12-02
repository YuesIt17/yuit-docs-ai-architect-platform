# Exercise — SSE event union

Week 5 of the academy, or earlier. Scratch file only: `tmp/learning/sse-event.ts`. Do not edit `client.ts` unless you open a normal change and a human accepts it.

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

## What the code does now

`chatStream` in `app/frontend/src/api/client.ts` keeps `event` as a `string`. On a `data:` line it `JSON.parse`s and then branches on `event === "meta"` or `event === "final"`. `onMeta` takes `Record<string, unknown>`. `onFinal` takes `ChatResponse`. A wrong event name drops the payload. That is a fact from the loop, not a judgment about SSE in general.

## Task

Define a discriminated union:

```ts
type SseEvent =
  | { type: "meta"; data: Record<string, unknown> }
  | { type: "final"; data: ChatResponse };
```

Write `parseLine(eventName: string, data: unknown): SseEvent | null` that returns null for any other name. Use a type predicate or a narrowing `if`. Do not use `any`.

## Hints

<details>
<summary>Hint 1</summary>

Check the name before you cast `data`. `ChatResponse` is already declared in `client.ts`. You may copy the type into the scratch file. Do not import the app unless the frontend toolchain is already installed.
</details>

<details>
<summary>Hint 2</summary>

`null` is the unknown-event path. Do not throw for `token` or other names the server might add later. The current parser ignores them.
</details>

## Teach-back

Why is a string compare weaker than a union when a third event appears? No solution is printed here. Compare your function with the loop in `chatStream` and list one behavior you handled and one you ignored on purpose.
