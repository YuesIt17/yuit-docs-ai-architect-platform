-- Allow the synthetic patch approval record. Execution stays false in the payload.
ALTER TABLE agent_platform.agent_run_side_effects
    DROP CONSTRAINT IF EXISTS agent_run_side_effects_kind_chk;

ALTER TABLE agent_platform.agent_run_side_effects
    ADD CONSTRAINT agent_run_side_effects_kind_chk CHECK (
        action_kind IN (
            'record_demo_policy_acknowledgement',
            'propose_synthetic_patch'
        )
    );
