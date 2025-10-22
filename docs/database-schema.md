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
        VARCHAR product_brand
        TEXT product_link
        TEXT reason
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
```

## Key Relationships

- **queries** is the main table that stores OpenAI query information
- **prompts** contains consumer-friendly prompts that queries reference via prompt_id (1:many)
- **recommendations** stores product recommendations linked to queries (1:many)
- **annotations** stores URL citations from the AI response linked to queries (1:many)
- **sources** stores web search sources used for each query (1:many)

## Foreign Key Constraints

All child tables have `ON DELETE CASCADE` constraints, meaning when a query is deleted, all related recommendations, annotations, and sources are automatically deleted as well.

## Notable Features

- All tables use UUID primary keys
- Full-text search indexes on text fields using PostgreSQL's GIN indexes
- Performance indexes on commonly queried fields
- `recommendation_ranks` in annotations uses PostgreSQL array type to store multiple rank associations