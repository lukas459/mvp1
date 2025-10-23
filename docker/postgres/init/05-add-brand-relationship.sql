-- Add brand relationship to recommendations table
-- Step 1: Add the foreign key column (nullable initially for migration)

ALTER TABLE recommendations 
ADD COLUMN product_brand_id INTEGER REFERENCES brand(id);

-- Create index for the new foreign key
CREATE INDEX IF NOT EXISTS idx_recommendations_product_brand_id ON recommendations(product_brand_id);