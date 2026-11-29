-- Phase 6 run ledger. Creates only the agent_platform schema.
-- LangGraph checkpoint tables in public are not modified.
-- The matching down script runs only when AGENT_RUN_MIGRATION_DOWN=1.

CREATE SCHEMA IF NOT EXISTS agent_platform;

CREATE TABLE IF NOT EXISTS agent_platform.schema_migrations (
    version text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS agent_platform.agent_runs (
    run_id uuid PRIMARY KEY,
    status text NOT NULL,
    state_version integer NOT NULL,
    idempotency_principal text NOT NULL,
    idempotency_key text NOT NULL,
    request_digest text NOT NULL,
    agent_id text NOT NULL,
    manifest_version text NOT NULL,
    runtime text NOT NULL,
    entrypoint text NOT NULL,
    action_kind text NOT NULL,
    initiator_user_id text NOT NULL,
    initiator_role text NOT NULL,
    input_digest text NOT NULL,
    policy_query text NOT NULL,
    action_digest text,
    proposal jsonb,
    session_id text,
    correlation_id text NOT NULL,
    request_id text NOT NULL,
    lease_owner text,
    lease_token uuid,
    lease_expires_at timestamptz,
    attempt_count integer NOT NULL DEFAULT 0,
    max_attempts integer NOT NULL,
    deadline_at timestamptz NOT NULL,
    approval_expires_at timestamptz,
    approved_by_user_id text,
    approved_by_role text,
    decision text,
    cancel_reason text,
    error_code text,
    outcome jsonb,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    CONSTRAINT agent_runs_status_chk CHECK (
        status IN (
            'queued',
            'running',
            'waiting_approval',
            'resuming',
            'succeeded',
            'failed',
            'cancelled'
        )
    ),
    CONSTRAINT agent_runs_version_chk CHECK (state_version >= 1),
    CONSTRAINT agent_runs_attempts_chk CHECK (attempt_count >= 0 AND max_attempts >= 1),
    CONSTRAINT agent_runs_idem_uq UNIQUE (idempotency_principal, idempotency_key)
);

CREATE INDEX IF NOT EXISTS agent_runs_due_idx
    ON agent_platform.agent_runs (status, created_at);

CREATE TABLE IF NOT EXISTS agent_platform.agent_run_events (
    run_id uuid NOT NULL REFERENCES agent_platform.agent_runs (run_id),
    seq bigint NOT NULL,
    event_type text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, seq)
);

CREATE TABLE IF NOT EXISTS agent_platform.agent_run_side_effects (
    side_effect_key text PRIMARY KEY,
    run_id uuid NOT NULL UNIQUE REFERENCES agent_platform.agent_runs (run_id),
    action_kind text NOT NULL,
    action_digest text NOT NULL,
    payload jsonb NOT NULL,
    committed_at timestamptz NOT NULL,
    CONSTRAINT agent_run_side_effects_kind_chk CHECK (
        action_kind = 'record_demo_policy_acknowledgement'
    )
);

CREATE TABLE IF NOT EXISTS agent_platform.agent_run_audit (
    audit_id bigserial PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES agent_platform.agent_runs (run_id),
    request_id text NOT NULL,
    user_id text NOT NULL,
    role text NOT NULL,
    action text NOT NULL,
    acl_decision text NOT NULL,
    agent_id text NOT NULL,
    manifest_version text NOT NULL,
    runtime text NOT NULL,
    flag_provider text NOT NULL DEFAULT '',
    error_code text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL
);
