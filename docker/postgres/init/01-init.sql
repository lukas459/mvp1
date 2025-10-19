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

-- Create recommendations table based on ProductRecommendation model
CREATE TABLE IF NOT EXISTS recommendations (
    recommendation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query_id UUID NOT NULL,
    rank INTEGER NOT NULL,
    product_model VARCHAR(500) NOT NULL,
    product_brand VARCHAR(255) NOT NULL,
    product_link TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    FOREIGN KEY (query_id) REFERENCES acp_queries_openai(query_id) ON DELETE CASCADE
);

-- Create indexes for recommendations table
CREATE INDEX IF NOT EXISTS idx_recommendations_query_id ON recommendations(query_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_rank ON recommendations(rank);
CREATE INDEX IF NOT EXISTS idx_recommendations_brand ON recommendations(product_brand);
CREATE INDEX IF NOT EXISTS idx_recommendations_model ON recommendations USING GIN (to_tsvector('english', product_model));
CREATE INDEX IF NOT EXISTS idx_recommendations_reason ON recommendations USING GIN (to_tsvector('english', reason));

-- Create annotations table for URL citations
CREATE TABLE IF NOT EXISTS annotations (
    annotation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query_id UUID NOT NULL,
    title VARCHAR(500),
    url TEXT NOT NULL,
    start_index INTEGER NOT NULL,
    end_index INTEGER NOT NULL,
    recommendation_ranks INTEGER[],
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    FOREIGN KEY (query_id) REFERENCES acp_queries_openai(query_id) ON DELETE CASCADE
);

-- Create indexes for annotations table
CREATE INDEX IF NOT EXISTS idx_annotations_query_id ON annotations(query_id);
CREATE INDEX IF NOT EXISTS idx_annotations_url ON annotations(url);
CREATE INDEX IF NOT EXISTS idx_annotations_recommendation_ranks ON annotations USING GIN(recommendation_ranks);

-- Create sources table for web search sources
CREATE TABLE IF NOT EXISTS sources (
    source_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query_id UUID NOT NULL,
    source_position INTEGER NOT NULL,
    url TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    FOREIGN KEY (query_id) REFERENCES acp_queries_openai(query_id) ON DELETE CASCADE
);

-- Create indexes for sources table
CREATE INDEX IF NOT EXISTS idx_sources_query_id ON sources(query_id);
CREATE INDEX IF NOT EXISTS idx_sources_position ON sources(source_position);
CREATE INDEX IF NOT EXISTS idx_sources_url ON sources(url);

-- Create prompts table for generated consumer-friendly prompts
CREATE TABLE IF NOT EXISTS prompts (
    prompt_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    attribute VARCHAR(500) NOT NULL,
    prompt TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for prompts table
CREATE INDEX IF NOT EXISTS idx_prompts_attribute ON prompts(attribute);
CREATE INDEX IF NOT EXISTS idx_prompts_attribute_text ON prompts USING GIN (to_tsvector('english', attribute));
CREATE INDEX IF NOT EXISTS idx_prompts_prompt_text ON prompts USING GIN (to_tsvector('english', prompt));