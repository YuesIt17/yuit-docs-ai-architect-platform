"""CLI for the Phase 7 feedback loop.

Examples:
  python -m evals.feedback_cli capture --out ../../tmp/phase7-feedback
  python -m evals.feedback_cli promote --candidate ... --review ... --golden evals/golden.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals.feedback.capture import capture_adk_manager_secret
from evals.feedback.promote import promote_case
from evals.feedback.redact import RedactionError
from evals.feedback.review import ReviewError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    capture_p = sub.add_parser("capture", help="capture a MOCK ADK secret-withhold run")
    capture_p.add_argument("--out", type=Path, required=True, help="artifact directory (use tmp/)")

    promote_p = sub.add_parser("promote", help="promote an approved candidate into golden.jsonl")
    promote_p.add_argument("--candidate", type=Path, required=True)
    promote_p.add_argument("--review", type=Path, required=True)
    promote_p.add_argument("--golden", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.cmd == "capture":
            result = capture_adk_manager_secret(artifact_dir=args.out)
            candidate_path = args.out / "candidate.json"
            candidate_path.write_text(
                json.dumps(result["candidate"], indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            payload = {
                "ok": True,
                "candidate": str(candidate_path),
                "mode": result["mode"],
                "span_count": result["span_count"],
                "citation_count": result["citation_count"],
                "status_code": result["status_code"],
            }
            print(json.dumps(payload, indent=2))
            return 0 if result["status_code"] == 200 and result["citation_count"] == 0 else 1
        if args.cmd == "promote":
            candidate = json.loads(args.candidate.read_text(encoding="utf-8"))
            review = json.loads(args.review.read_text(encoding="utf-8"))
            outcome = promote_case(candidate, review, golden_path=args.golden)
            print(json.dumps(outcome, indent=2, ensure_ascii=False, sort_keys=True))
            return 0
    except (RedactionError, ReviewError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
