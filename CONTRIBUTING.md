# Contributing

This is a public portfolio. Write UI, docs, code, comments, and commits in English.

The repository has no `LICENSE` file yet. Do not assume a license. The owner must choose one before a release. See [ADR-023](architecture/adr/ADR-023-license-requires-owner.md).

## Changes

Work on a branch and open a pull request. Do not commit to `main`. Use Conventional Commits: `feat:`, `fix:`, `docs:`, `chore:`.

Do not commit credentials, `tmp/` reports, or generated diagram outputs. Claim only what you ran. Label the rest "not verified".

Backend checks, from `app/backend`:

```bash
uv sync --extra dev --extra ocr --extra queue
OTEL_SDK_DISABLED=true .venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m ruff check .
```

On macOS and Linux the interpreter is `.venv/bin/python`. CI uses Python 3.12.

## Support

This project has no paid support and no uptime commitment. Security reports go through [SECURITY.md](SECURITY.md).
