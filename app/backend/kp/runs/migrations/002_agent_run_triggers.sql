-- Phase 11 trigger identity. The acknowledgement side-effect table is not modified.
-- Its check constraint stays record_demo_policy_acknowledgement.

CREATE TABLE IF NOT EXISTS agent_platform.agent_run_triggers (
    event_id uuid NOT NULL,
    rule_version text NOT NULL,
    agent_id text NOT NULL,
    document_version integer NOT NULL,
    run_id uuid NOT NULL REFERENCES agent_platform.agent_runs (run_id),
    causal_depth integer NOT NULL,
    token_budget integer NOT NULL,
    created_at timestamptz NOT NULL,
    PRIMARY KEY (event_id, rule_version, agent_id, document_version),
    CONSTRAINT agent_run_triggers_depth_chk CHECK (causal_depth = 1),
    CONSTRAINT agent_run_triggers_budget_chk CHECK (token_budget >= 1)
);
