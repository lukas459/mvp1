# Database Schema Diagram

```mermaid
erDiagram
    queries {
        UUID query_id PK
        BIGINT timestamp
        UUID prompt_id FK
        VARCHAR openai_websearch_tool_user_location_city
        VARCHAR openai_websearch_tool_user_location_country
        VARCHAR openai_websearch_tool_user_location_region
        VARCHAR openai_websearch_tool_user_location_timezone
        VARCHAR openai_websearch_tool_search_context_size
        DECIMAL openai_created_at
        VARCHAR openai_status
        TEXT openai_error
        TEXT openai_incomplete_details
        TEXT openai_instructions
        VARCHAR openai_model
        DECIMAL openai_temperature
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    recommendations {
        UUID recommendation_id PK
        UUID query_id FK
        INTEGER rank
        VARCHAR product_model
        INTEGER product_brand_id FK
        TEXT product_link
        TEXT reason
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    brand {
        INTEGER id PK
        VARCHAR slug UK
        VARCHAR name
        TEXT[] alternative_names
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    annotations {
        UUID annotation_id PK
        UUID query_id FK
        VARCHAR title
        TEXT url
        INTEGER start_index
        INTEGER end_index
        INTEGER[] recommendation_ranks
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    sources {
        UUID source_id PK
        UUID query_id FK
        INTEGER source_position
        TEXT url
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    prompts {
        UUID prompt_id PK
        VARCHAR attribute
        TEXT prompt
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    queries ||--o{ recommendations : "has many"
    queries ||--o{ annotations : "has many"
    queries ||--o{ sources : "has many"
    prompts ||--o{ queries : "referenced by"
    brand ||--o{ recommendations : "categorizes"
```

## Key Relationships

- **queries** is the main table that stores OpenAI query information
- **prompts** contains consumer-friendly prompts that queries reference via prompt_id (1:many)
- **brand** stores normalized brand information for product categorization (1:many with recommendations)
- **recommendations** stores product recommendations linked to queries and brands (many:1 with queries and brands)
- **annotations** stores URL citations from the AI response linked to queries (1:many)
- **sources** stores web search sources used for each query (1:many)

## Foreign Key Constraints

All child tables have `ON DELETE CASCADE` constraints, meaning when a query is deleted, all related recommendations, annotations, and sources are automatically deleted as well. The brand table is referenced by recommendations via `product_brand_id` with a standard foreign key constraint.

## Notable Features

- Most tables use UUID primary keys (except brand table which uses auto-incrementing integer)
- Full-text search indexes on text fields using PostgreSQL's GIN indexes
- Performance indexes on commonly queried fields
- `recommendation_ranks` in annotations uses PostgreSQL array type to store multiple rank associations
- `alternative_names` in brand table uses PostgreSQL array type for brand deduplication
- Brand table includes unique slug constraint for URL-friendly identifiers
- Comprehensive indexing on brand table for name, slug, and alternative names searches

## Brand Table Details

The **brand** table normalizes brand data and eliminates duplication by providing a centralized store for brand information.

### Key Features:

- **Normalization**: Recommendations reference brands via `product_brand_id` foreign key instead of storing text
- **Deduplication**: Uses fuzzy matching to prevent duplicate brands (case-insensitive, trimmed text, alternative names)
- **URL-friendly slugs**: Each brand has a unique slug for use in web applications and URLs
- **Alternative names**: Array field supports multiple variations of brand names for better matching
- **Data integrity**: Foreign key constraints ensure referential integrity

### Brand Matching Strategy:

When processing new recommendations, the system attempts to match brands using:
1. Exact name match (case-insensitive)
2. Trimmed name match 
3. Alternative names array match

If no match is found, a new brand record is created with an auto-generated slug.