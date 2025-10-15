-- Database initialization script for data-ai-pipelines
-- This script runs when the PostgreSQL container starts for the first time

-- Create extensions that might be useful for AI/ML workloads
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Create acp_queries_openai table based on the CSV structure
CREATE TABLE IF NOT EXISTS acp_queries_openai (
    query_id UUID PRIMARY KEY,
    timestamp BIGINT NOT NULL,
    user_query TEXT NOT NULL,
    openai_websearch_tool_user_location_city VARCHAR(255),
    openai_websearch_tool_user_location_country VARCHAR(10),
    openai_websearch_tool_user_location_region VARCHAR(10),
    openai_websearch_tool_user_location_timezone VARCHAR(255),
    openai_websearch_tool_search_context_size VARCHAR(50),
    openai_created_at DECIMAL,
    openai_status VARCHAR(50),
    openai_error TEXT,
    openai_incomplete_details TEXT,
    openai_instructions TEXT,
    openai_model VARCHAR(100),
    openai_temperature DECIMAL(3,2),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_acp_queries_openai_timestamp ON acp_queries_openai(timestamp);
CREATE INDEX IF NOT EXISTS idx_acp_queries_openai_status ON acp_queries_openai(openai_status);
CREATE INDEX IF NOT EXISTS idx_acp_queries_openai_model ON acp_queries_openai(openai_model);
CREATE INDEX IF NOT EXISTS idx_acp_queries_openai_user_query ON acp_queries_openai USING GIN (to_tsvector('english', user_query));