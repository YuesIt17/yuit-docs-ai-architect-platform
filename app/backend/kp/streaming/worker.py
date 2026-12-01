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
    review = None
    if settings.kafka_bootstrap_servers:
        from kp.deps import get_container
        from kp.streaming.trigger import wire_kafka_review

        review = wire_kafka_review(stream, get_container().run_service)
    try:
        for _ in range(max(1, args.passes)):
            stream.drain()
            if review is not None:
                review.execute()
    finally:
        close = getattr(stream.bus, "close", None)
        if close is not None:
            close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
