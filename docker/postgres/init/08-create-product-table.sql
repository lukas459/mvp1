-- Create product table with brand relationship
-- This table stores product information with reference to brand table
-- Following the same pattern as brand table: slug (normalized), name (readable), alternative_names (readable alternatives)

CREATE TABLE IF NOT EXISTS product (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    alternative_names TEXT[],
    brand_id INTEGER NOT NULL REFERENCES brand(id) ON DELETE RESTRICT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for optimal performance
-- Slug-based searches (normalized, fast lookups)
CREATE INDEX IF NOT EXISTS idx_product_slug ON product(slug);

-- Name-based searches (readable names)
CREATE INDEX IF NOT EXISTS idx_product_name ON product(name);
CREATE INDEX IF NOT EXISTS idx_product_name_text ON product USING GIN (to_tsvector('english', name));

-- Alternative names array searches using GIN index
CREATE INDEX IF NOT EXISTS idx_product_alternative_names ON product USING GIN(alternative_names);

-- Full-text search across all text arrays for deduplication
CREATE INDEX IF NOT EXISTS idx_product_alternative_names_text ON product USING GIN(array_to_tsvector(alternative_names));

-- Composite index for efficient lookups combining name and alternatives
CREATE INDEX IF NOT EXISTS idx_product_all_names_text ON product USING GIN(
    (to_tsvector('english', name) || array_to_tsvector(alternative_names))
);

-- Brand relationship lookups
CREATE INDEX IF NOT EXISTS idx_product_brand_id ON product(brand_id);

-- Composite indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_product_slug_brand ON product(slug, brand_id);
CREATE INDEX IF NOT EXISTS idx_product_name_brand ON product(name, brand_id);

-- Timestamps for auditing and data management
CREATE INDEX IF NOT EXISTS idx_product_created_at ON product(created_at);
CREATE INDEX IF NOT EXISTS idx_product_updated_at ON product(updated_at);