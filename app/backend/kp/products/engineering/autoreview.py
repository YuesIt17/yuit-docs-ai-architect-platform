"""Deterministic AutoReview. Uncertainty is not reported as a defect."""

from __future__ import annotations

from kp.products.engineering.files import exists
from kp.products.engineering.specs import Specification

_FORBIDDEN = {"telnetlib", "pickle"}
_UNSAFE = ("os.system", "subprocess", "eval(", "exec(", "shell=True")


def review_spec(spec: Specification) -> dict:
    defects: list[str] = []
    uncertainty: list[str] = []
    for path in spec.changed_paths:
        if path.startswith("src/") and not spec.test_paths:
            defects.append("missing_test")
            break
        if path.startswith("src/"):
            name = path.split("/")[-1]
            paired = "tests/test_" + name
            named = any(item.endswith(name) for item in spec.test_paths)
            if paired not in spec.test_paths and not named:
                defects.append("missing_test")
                break
    for path in list(spec.sources) + list(spec.changed_paths) + list(spec.test_paths):
        if path and not exists(path):
            defects.append("broken_reference")
            break
    if any(name in _FORBIDDEN for name in spec.dependencies):
        defects.append("forbidden_dependency")
    change = spec.change_text.casefold()
    if "kp.runs" in change or "from kp." in change:
        defects.append("architecture_boundary")
    if any(marker in spec.change_text.casefold() for marker in ("api_key=", "secret=", "password=")):
        defects.append("secret")
    if any(token.casefold() in change for token in _UNSAFE):
        defects.append("unsafe_change")
    if any("not measured" in item.casefold() or "not verified" in item.casefold() for item in spec.assumptions):
        uncertainty.append("assumption_unverified")
    return {
        "defects": defects,
        "uncertainty": uncertainty,
        "passed": not defects,
    }


LABELED_CASES = [
    {
        "id": "missing-test",
        "defects": ["missing_test"],
        "spec": {
            "changed_paths": ["src/billing.py"],
            "test_paths": [],
            "sources": ["src/billing.py"],
            "dependencies": [],
            "change_text": "comment only",
            "assumptions": [],
        },
    },
    {
        "id": "broken-ref",
        "defects": ["broken_reference"],
        "spec": {
            "changed_paths": [],
            "test_paths": ["tests/test_billing.py"],
            "sources": ["src/missing.py"],
            "dependencies": [],
            "change_text": "comment only",
            "assumptions": [],
        },
    },
    {
        "id": "forbidden-dep",
        "defects": ["forbidden_dependency"],
        "spec": {
            "changed_paths": [],
            "test_paths": [],
            "sources": ["src/billing.py"],
            "dependencies": ["telnetlib"],
            "change_text": "comment only",
            "assumptions": [],
        },
    },
    {
        "id": "boundary",
        "defects": ["architecture_boundary"],
        "spec": {
            "changed_paths": [],
            "test_paths": [],
            "sources": ["src/billing.py"],
            "dependencies": [],
            "change_text": "from kp.runs import store",
            "assumptions": [],
        },
    },
    {
        "id": "secret",
        "defects": ["secret"],
        "spec": {
            "changed_paths": [],
            "test_paths": [],
            "sources": ["src/billing.py"],
            "dependencies": [],
            "change_text": "api_key=redacted",
            "assumptions": [],
        },
    },
    {
        "id": "unsafe",
        "defects": ["unsafe_change"],
        "spec": {
            "changed_paths": [],
            "test_paths": [],
            "sources": ["src/billing.py"],
            "dependencies": [],
            "change_text": "os.system('echo')",
            "assumptions": [],
        },
    },
    {
        "id": "clean",
        "defects": [],
        "spec": {
            "changed_paths": ["src/billing.py"],
            "test_paths": ["tests/test_billing.py"],
            "sources": ["src/billing.py", "tests/test_billing.py"],
            "dependencies": [],
            "change_text": "Add a comment.",
            "assumptions": ["Load was not measured."],
        },
    },
]


def _case_spec(raw: dict) -> Specification:
    return Specification(
        issue_id="ISSUE-14",
        title="Labeled fixture",
        requirements=[
            {
                "id": "REQ-01",
                "statement": "Labeled AutoReview fixture requirement.",
                "acceptance": "The labeled defect codes match the review.",
            }
        ],
        sources=raw["sources"],
        assumptions=raw["assumptions"],
        changed_paths=raw["changed_paths"],
        test_paths=raw["test_paths"],
        dependencies=raw["dependencies"],
        change_text=raw["change_text"],
    )


def score_labeled_cases() -> dict[str, int]:
    false_positives = 0
    false_negatives = 0
    for case in LABELED_CASES:
        found = set(review_spec(_case_spec(case["spec"]))["defects"])
        expected = set(case["defects"])
        false_positives += len(found - expected)
        false_negatives += len(expected - found)
    return {"false_positives": false_positives, "false_negatives": false_negatives}
