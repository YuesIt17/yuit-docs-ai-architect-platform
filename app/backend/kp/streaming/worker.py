"""One bounded relay and consume pass. The API does not start this on import.

    python -m kp.streaming.worker

STREAMING_KNOWLEDGE must be 1. The default ingest path does not call this module.
"""

from __future__ import annotations

import argparse

from kp.config import get_settings
from kp.streaming.pipeline import build_knowledge_stream


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Drain the knowledge outbox once")
    parser.add_argument("--passes", type=int, default=1)
    args = parser.parse_args(argv)
    settings = get_settings()
    if not settings.streaming_knowledge:
        raise SystemExit("STREAMING_KNOWLEDGE is off")
    stream = build_knowledge_stream(settings)
    for _ in range(max(1, args.passes)):
        stream.drain()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
