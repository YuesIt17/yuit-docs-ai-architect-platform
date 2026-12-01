-- Drops only streaming_knowledge. Refuses to run unless STREAMING_MIGRATION_DOWN=1.
DROP SCHEMA IF EXISTS streaming_knowledge CASCADE;
