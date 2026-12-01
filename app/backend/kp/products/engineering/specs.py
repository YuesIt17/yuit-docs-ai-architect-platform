"""Structured specification artifacts. Repository text is untrusted data."""

from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, Field

from kp.products.engineering.files import exists, read_text


class Requirement(BaseModel):
    id: str = Field(pattern=r"^REQ-[0-9]{2}$")
    statement: str = Field(min_length=8, max_length=400)
    acceptance: str = Field(min_length=8, max_length=400)


class Specification(BaseModel):
    issue_id: str = Field(pattern=r"^ISSUE-[0-9]+$")
    title: str
    requirements: list[Requirement]
    sources: list[str]
    assumptions: list[str]
    changed_paths: list[str] = Field(default_factory=list)
    test_paths: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    change_text: str = ""


def specification_hash(spec: Specification) -> str:
    raw = json.dumps(spec.model_dump(), sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def generate_issue_spec(issue_id: str = "ISSUE-14") -> Specification:
    if issue_id != "ISSUE-14":
        raise FileNotFoundError(issue_id)
    issue = read_text("ISSUE-14.md")
    sources = ["ISSUE-14.md", "src/billing.py", "tests/test_billing.py", "adr/001-synthetic.md"]
    for path in sources:
        if not exists(path):
            raise FileNotFoundError(path)
    title = issue.splitlines()[0].lstrip("# ").strip()
    spec = Specification(
        issue_id=issue_id,
        title=title,
        requirements=[
            Requirement(
                id="REQ-01",
                statement="Add a reviewer-visible comment to the synthetic billing total.",
                acceptance="The candidate patch is text only and tests/test_billing.py still applies.",
            )
        ],
        sources=sources,
        assumptions=["Load and latency were not measured for this fixture."],
        changed_paths=["src/billing.py"],
        test_paths=["tests/test_billing.py"],
        dependencies=[],
        change_text="Add a comment. Do not import platform modules or open a socket.",
    )
    return spec
