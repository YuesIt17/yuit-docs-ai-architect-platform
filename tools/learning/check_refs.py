"""Check relative Markdown links and source_commit markers.

Scans the learning docs, the engineering harness, and project skills.
Exits 1 when a local link target is missing or a source_commit is not an
ancestor of HEAD. Does not prove that prose matches code.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCAN = (
    ROOT / "docs" / "learning",
    ROOT / "docs" / "agent-platform" / "engineering",
    ROOT / ".agents" / "skills",
)
LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
COMMIT = re.compile(r"source_commit:\s*([0-9a-fA-F]{7,40})")


def _local_target(page: Path, url: str) -> Path | None:
    target = url.strip().split()[0]
    if target.startswith(("#", "mailto:", "http://", "https://")):
        return None
    path = target.split("#", 1)[0]
    if not path:
        return None
    return (page.parent / path).resolve()


def _ancestor(sha: str) -> str | None:
    full = subprocess.run(
        ["git", "rev-parse", "--verify", f"{sha}^{{commit}}"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if full.returncode != 0:
        return f"unknown commit {sha}"
    check = subprocess.run(
        ["git", "merge-base", "--is-ancestor", full.stdout.strip(), "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if check.returncode != 0:
        return f"{sha} is not an ancestor of HEAD"
    return None


def main() -> int:
    problems: list[str] = []
    pages = 0
    for base in SCAN:
        if not base.exists():
            continue
        for page in base.rglob("*.md"):
            pages += 1
            text = page.read_text(encoding="utf-8")
            for match in LINK.finditer(text):
                target = _local_target(page, match.group(1))
                if target is None:
                    continue
                if not target.exists():
                    rel = page.relative_to(ROOT)
                    problems.append(f"{rel}: missing {match.group(1)}")
            for match in COMMIT.finditer(text):
                failure = _ancestor(match.group(1))
                if failure:
                    rel = page.relative_to(ROOT)
                    problems.append(f"{rel}: {failure}")
    if problems:
        print("\n".join(problems))
        return 1
    print(f"ok: {pages} markdown files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
