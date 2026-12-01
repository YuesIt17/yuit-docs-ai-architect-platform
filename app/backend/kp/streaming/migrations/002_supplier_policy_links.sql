-- One join row for the synthetic supplier-policy enrichment. Phase 10.
-- Not a second publisher. The application outbox is the only source.

CREATE TABLE IF NOT EXISTS streaming_knowledge.supplier_policy_links (
    supplier_id text PRIMARY KEY,
    doc_id text NOT NULL,
    policy_version bigint NOT NULL,
    event_id uuid NOT NULL,
    status text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT supplier_policy_links_status_chk CHECK (status IN ('published', 'revoked')),
    CONSTRAINT supplier_policy_links_version_chk CHECK (policy_version >= 1)
);
