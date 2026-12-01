# Design

`SingleDocWriter.apply` runs before `commit_pending`. A writer exception returns `crashed`. Quarantine stores a redacted payload. `KafkaBus` keeps one consumer, commits after a fetched batch, and seeks back on redelivery. `wire_kafka_review` attaches the Phase 11 trigger only when bootstrap servers are configured.
