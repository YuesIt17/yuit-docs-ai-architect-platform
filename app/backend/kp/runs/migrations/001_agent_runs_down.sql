-- Drops ONLY the Phase 6 agent_platform schema.
-- kp.runs.postgres.drop_agent_platform_schema refuses to execute this file
-- unless AGENT_RUN_MIGRATION_DOWN=1. Do not run it against a database whose
-- other schemas you need; this statement does not touch public.

DROP SCHEMA IF EXISTS agent_platform CASCADE;
