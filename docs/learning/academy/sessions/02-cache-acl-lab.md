# Session 02 — Cache ACL lab

30–45 minutes. Mode: guided coding. You write first. Production files stay unmodified.

<!-- source_commit: 1cf77d982948ec567884aab0387120e718d4a184 -->

## Recall (5 min)

From session 01, where does a cache hit return relative to `KnowledgeAgent`? If you are not sure, say so. Then look only at the docstring at the top of `app/backend/kp/application/chat.py`.

## Walkthrough (10 min)

Read `ChatService._lookup_cache` and the signature of `_authorize_cached_sources`. Do not read the body of `_authorize_cached_sources` yet. You need to know that it receives a `Principal` and a `CacheEntry`, and that a false result becomes a miss.

Also read the signature of `can_access` in `kp/security/rbac.py`. Not the body.

## Hands-on (15–20 min)

Create `tmp/learning/cache_acl.py` (the `tmp/` directory is gitignored). Implement:

```python
def cached_sources_visible(documents: dict, source_ids: list[str], allowed) -> bool:
    """Return whether every cached source id is still present and allowed.

    `allowed(doc) -> bool` is provided by the caller. Missing ids are not visible.
    An empty source_ids list is not visible.
    """
```

Cases to satisfy before you open the production body:

1. One id, document present, `allowed` returns true → true.
2. One id missing from `documents` → false.
3. Document present, `allowed` returns false → false.
4. Empty `source_ids` → false.

<details>
<summary>Hint 1</summary>

Walk the ids. Return false on the first failure. Do not catch exceptions from `allowed`.
</details>

<details>
<summary>Hint 2</summary>

An empty list would otherwise return true from a loop that never runs. Decide that case before the loop.
</details>

<details>
<summary>Hint 3</summary>

The production method also refreshes classification fields on the cached citations. Your scratch function does not need to mutate inputs. Note that difference when you compare.
</details>

Open `_authorize_cached_sources` only after the four cases pass. Write down one behavior your function does not copy. That gap is the point.

## Teach-back (5 min)

Why must a cache hit check ACL again if the original answer was allowed? Answer in your private notes. A written answer is `practiced`. Teaching it without the file on another day is what you can mark `demonstrated`.
