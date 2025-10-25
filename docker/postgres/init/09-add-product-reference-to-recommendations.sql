-- Add product_id reference to recommendations table
-- This creates a proper foreign key relationship between recommendations and products

-- Add the product_id column as NOT NULL
-- Note: This should only be run after product migration is complete
ALTER TABLE recommendations 
ADD COLUMN product_id INTEGER NOT NULL;

-- Add foreign key constraint
ALTER TABLE recommendations 
ADD CONSTRAINT fk_recommendations_product_id 
FOREIGN KEY (product_id) REFERENCES product(id) ON DELETE RESTRICT;

-- Create index for product_id lookups
CREATE INDEX IF NOT EXISTS idx_recommendations_product_id ON recommendations(product_id);

-- Create composite index for common query patterns
CREATE INDEX IF NOT EXISTS idx_recommendations_product_brand ON recommendations(product_id, product_brand_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_query_product ON recommendations(query_id, product_id);