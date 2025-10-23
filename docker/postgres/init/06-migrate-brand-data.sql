-- Migrate existing brand data from recommendations to brand table
-- Step 2-4: Extract unique brands, generate slugs, and insert into brand table

-- Function to create URL-friendly slugs (using hyphens for spaces)
CREATE OR REPLACE FUNCTION slugify(input_text TEXT) RETURNS TEXT AS $$
BEGIN
    -- Convert to lowercase, replace spaces with hyphens, remove special chars
    RETURN LOWER(
        REGEXP_REPLACE(
            REGEXP_REPLACE(
                TRIM(input_text), 
                '\s+', '-', 'g'  -- Replace spaces with hyphens
            ), 
            '[^a-z0-9\-]', '', 'g'  -- Remove non-alphanumeric except hyphens
        )
    );
END;
$$ LANGUAGE plpgsql;

-- Insert unique brands from recommendations into brand table
INSERT INTO brand (name, slug)
SELECT DISTINCT 
    product_brand as name,
    slugify(product_brand) as slug
FROM recommendations 
WHERE product_brand IS NOT NULL 
    AND TRIM(product_brand) != ''
    AND slugify(product_brand) NOT IN (SELECT slug FROM brand)  -- Avoid duplicates
ORDER BY product_brand;

-- Step 5: Update recommendations to link to brand table
UPDATE recommendations 
SET product_brand_id = brand.id
FROM brand 
WHERE recommendations.product_brand = brand.name;

-- Clean up the slugify function (optional, comment out if you want to keep it)
DROP FUNCTION IF EXISTS slugify(TEXT);