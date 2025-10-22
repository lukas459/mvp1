-- Migration: Add prompt_id reference to queries table
-- Phase 1: Add nullable prompt_id column with foreign key constraint

-- Add prompt_id column to queries table (nullable initially)
ALTER TABLE queries 
ADD COLUMN prompt_id UUID;

-- Add foreign key constraint to prompts table
ALTER TABLE queries 
ADD CONSTRAINT fk_queries_prompt_id 
FOREIGN KEY (prompt_id) REFERENCES prompts(prompt_id) ON DELETE SET NULL;

-- Add index for better query performance
CREATE INDEX IF NOT EXISTS idx_queries_prompt_id ON queries(prompt_id);