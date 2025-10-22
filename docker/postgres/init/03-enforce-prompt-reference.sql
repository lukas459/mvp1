-- Migration: Enforce prompt_id non-null constraint and remove user_query column
-- Phase 3: Make prompt_id column NOT NULL and drop user_query (data now in prompts table)

ALTER TABLE queries 
ALTER COLUMN prompt_id SET NOT NULL;

-- Drop user_query column since data is now referenced via prompt_id
ALTER TABLE queries 
DROP COLUMN user_query;