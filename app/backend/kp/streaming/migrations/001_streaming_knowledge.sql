-- Authoritative streaming schema. This is not the unused outbox table in init.sql.
-- Applied by the streaming store the same way the run ledger applies its migration.

CREATE SCHEMA IF NOT EXISTS streaming_knowledge;

CREATE TABLE IF NOT EXISTS streaming_knowledge.schema_migrations (
    version text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS streaming_knowledge.document_heads (
    doc_id text PRIMARY KEY,
    version bigint NOT NULL,
    classification text NOT NULL,
    allowed_roles jsonb NOT NULL,
    content_hash text NOT NULL,
    status text NOT NULL,
    title text NOT NULL,
    corpus text NOT NULL,
    body text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT document_heads_status_chk CHECK (status IN ('published', 'revoked', 'quarantined')),
    CONSTRAINT document_heads_version_chk CHECK (version >= 1)
);

CREATE TABLE IF NOT EXISTS streaming_knowledge.outbox (
    event_id uuid PRIMARY KEY,
    event_type text NOT NULL,
    schema_version integer NOT NULL,
    doc_id text NOT NULL,
    doc_version bigint NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz
);

CREATE INDEX IF NOT EXISTS outbox_unpublished_idx
    ON streaming_knowledge.outbox (created_at)
    WHERE published_at IS NULL;

CREATE TABLE IF NOT EXISTS streaming_knowledge.consumer_offsets (
    consumer_id text NOT NULL,
    partition_key text NOT NULL,
    offset_value bigint NOT NULL,
    PRIMARY KEY (consumer_id, partition_key)
);

CREATE TABLE IF NOT EXISTS streaming_knowledge.applied_events (
    event_id uuid PRIMARY KEY,
    consumer_id text NOT NULL,
    applied_version bigint NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS streaming_knowledge.quarantine (
    event_id text PRIMARY KEY,
    reason text NOT NULL,
    payload jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);
