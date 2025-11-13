-- Add attribute_value column to prompts table to support attribute-value pairs
-- This migration adds support for storing specific values for each attribute
-- For example: attribute="weight", attribute_value="200_g"

ALTER TABLE prompts 
ADD COLUMN IF NOT EXISTS attribute_value VARCHAR(255);

-- Create index on attribute_value column for better query performance
CREATE INDEX IF NOT EXISTS idx_prompts_attribute_value ON prompts(attribute_value);

-- Create composite index on attribute and attribute_value for efficient lookups
CREATE INDEX IF NOT EXISTS idx_prompts_attribute_attribute_value ON prompts(attribute, attribute_value);

-- Add comment to document the column
COMMENT ON COLUMN prompts.attribute_value IS 'Optional specific value for the attribute (e.g., 200_g for weight attribute)';