# Release candidate checklist

Version named in the unpublished client: `0.2.0rc1`. This is not a git tag.

| Item | State |
| --- | --- |
| License chosen by the owner | Open. No `LICENSE` file |
| Python 3.12 CI for this branch | Not run yet. Local interpreter is 3.14.6 |
| ruff, pytest, architecture, MOCK eval | Passed on 2026-12-01. See [productization-baseline.md](./productization-baseline.md) |
| Live LiteLLM, Ollama, Flagd, Grafana, Kafka review, Helm NetworkPolicy | Not verified |
| Patch execution | Not implemented |
| Package upload, tag, or public post | Not done |

Compatibility: the client speaks the existing `/v1/agents` routes and the new `/v1/products` routes. Streaming reconnect starts a new invoke. It does not resume a cursor.

Rollback: disable the product manifests or revert the branch. Streaming stays off by default.

Recommendation: review the pull request. Do not tag.
