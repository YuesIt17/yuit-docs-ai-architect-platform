# Session 01 — Request path

30–45 minutes. Modes: explain, then walkthrough. Language of explanation: your choice. Names stay as in the source.

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

## Recall (5 min)

Without opening files, say where a chat POST enters the Python process and name two nodes you expect before the model is called. Write them down.

## Walkthrough (10 min)

Open these, in this order.

1. `app/frontend/src/api/client.ts`, function `chat`. It POSTs `/v1/chat` through `api`, which prefixes `API_BASE` (default `/api`).
2. `app/backend/kp/api/chat.py`, function `chat`. It calls `ChatService.handle`.
3. `app/backend/kp/application/chat.py`, method `handle`. Find the cache lookup and `require_agent` before you read the graph.
4. `app/backend/kp/agent/graph.py`, method `_build`.

Facts from `_build`: entry is `guard_input`. `route` then branches to `contextualize`, `label_recognize`, or `guard_output`. The chat branch goes `contextualize` → `graph_retrieve` → `vector_retrieve`, then either `refine_retrieve` or `synthesize`. `synthesize` always goes to `guard_output` then `commit_turn`.

Inference, labeled as such: a label upload is the `label_recognize` branch because `guard_input` special-cases `modality == "label"`. Confirm that in `guard_input` before you repeat it.

The UI and the API are separated by the BFF only when the browser uses `/api`. Demo mode sets a role bearer in `send`. That difference is session 03. Do not mix it into the graph.

## Hands-on (15–20 min)

On paper, list the edges out of `route` and out of `vector_retrieve`. Then read `_after_route` and `_after_vector` and mark each edge you missed. Note the condition for `refine` (empty citations, or every score under 0.25, and `retrieval_refine_max` at least 1). If the setting is 0, refine does not run. Check the default in `kp/config.py` and write it down. Do not change it.

## Teach-back (5 min)

In a few sentences, explain why `commit_turn` is after `guard_output`. What would be stored if the order were reversed? Keep this in your private notes.

Progress for this topic starts at `explained` only after the teach-back. It is not `demonstrated` until you can redraw the edges on a later day without the file.
