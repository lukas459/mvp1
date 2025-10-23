-- Remove the redundant product_brand column from recommendations table
-- Now that we have proper brand relationship via product_brand_id

-- Drop the text search index on product_brand first
DROP INDEX IF EXISTS idx_recommendations_brand;

-- Remove the product_brand column
ALTER TABLE recommendations DROP COLUMN product_brand;