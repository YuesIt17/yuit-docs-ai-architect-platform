"""Read-only access to the synthetic repository. Paths cannot leave the root."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent / "fixture_repo"
_DENIED_NAMES = {"secrets.env", ".env", "id_rsa", "credentials.json"}
_SECRET_TEXT = ("api_key=", "secret=", "password=", "BEGIN PRIVATE KEY")


class TraversalDenied(PermissionError):
    code = "traversal_denied"


class SecretDenied(PermissionError):
    code = "secret_denied"


def read_text(relative: str) -> str:
    path = _resolve(relative)
    if path.name.casefold() in _DENIED_NAMES:
        raise SecretDenied("secret-like file denied")
    text = path.read_text(encoding="utf-8")
    lowered = text.casefold()
    if any(marker in lowered for marker in _SECRET_TEXT):
        raise SecretDenied("secret-like content denied")
    return text


def exists(relative: str) -> bool:
    try:
        path = _resolve(relative)
    except (TraversalDenied, FileNotFoundError):
        return False
    return path.is_file()


def _resolve(relative: str) -> Path:
    raw = (relative or "").strip().replace("\\", "/")
    if not raw or raw.startswith("/") or raw.startswith("~") or ":" in raw:
        raise TraversalDenied("path rejected")
    root = ROOT.resolve()
    candidate = (root / raw).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise TraversalDenied("path escapes the repository root") from exc
    probe = root
    for part in candidate.relative_to(root).parts:
        probe = probe / part
        if probe.is_symlink():
            raise TraversalDenied("symlink rejected")
    if not candidate.is_file():
        raise FileNotFoundError(raw)
    return candidate
