-- Create brand table for brand management and deduplication
-- This table stores brand information with alternative names for matching

CREATE TABLE IF NOT EXISTS brand (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    alternative_names TEXT[],
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for optimal performance
-- Primary lookup by slug (for URLs and API endpoints)
CREATE UNIQUE INDEX IF NOT EXISTS idx_brand_slug ON brand(slug);

-- Name-based searches
CREATE INDEX IF NOT EXISTS idx_brand_name ON brand(name);
CREATE INDEX IF NOT EXISTS idx_brand_name_text ON brand USING GIN (to_tsvector('english', name));

-- Alternative names array searches using GIN index
CREATE INDEX IF NOT EXISTS idx_brand_alternative_names ON brand USING GIN(alternative_names);

-- Full-text search across all text arrays for deduplication
CREATE INDEX IF NOT EXISTS idx_brand_alternative_names_text ON brand USING GIN(array_to_tsvector(alternative_names));

-- Composite index for efficient lookups combining name and alternatives
CREATE INDEX IF NOT EXISTS idx_brand_all_names_text ON brand USING GIN(
    (to_tsvector('english', name) || array_to_tsvector(alternative_names))
);

-- Timestamps for auditing and data management
CREATE INDEX IF NOT EXISTS idx_brand_created_at ON brand(created_at);
CREATE INDEX IF NOT EXISTS idx_brand_updated_at ON brand(updated_at);