"""
PostgreSQL implementation for saving queries.
"""

import logging
import os
from typing import Any
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from .interfaces import (
    AnnotationRepository,
    BrandRepository,
    ProductRepository,
    PromptRepository,
    QueryRepository,
    RecommendationRepository,
    SourceRepository,
)
from .models import ACPQuery, Annotation, Brand, Product, Prompt, Recommendation, Source

logger = logging.getLogger(__name__)


class PostgreSQLBase:
    """Base class for PostgreSQL repositories with shared connection logic."""

    def __init__(self, connection_string: str | None = None):
        self.connection_string = connection_string or self._build_connection_string()
        self._connection: psycopg.Connection | None = None

    def _build_connection_string(self) -> str:
        """Build connection string from environment variables."""
        host = os.getenv('POSTGRES_HOST')
        port = os.getenv('POSTGRES_PORT')
        database = os.getenv('POSTGRES_DB')
        user = os.getenv('POSTGRES_USER')
        password = os.getenv('POSTGRES_PASSWORD')

        return f"postgresql://{user}:{password}@{host}:{port}/{database}"

    def _get_connection(self) -> psycopg.Connection:
        """Get or create database connection."""
        if not self._connection or self._connection.closed:
            self._connection = psycopg.connect(
                self.connection_string,
                row_factory=dict_row
            )
        return self._connection

    def close(self):
        """Close the database connection."""
        if self._connection and not self._connection.closed:
            self._connection.close()


class PostgreSQLQueryRepository(PostgreSQLBase, QueryRepository):
    """PostgreSQL implementation for saving queries."""

    def save_query(self, query: ACPQuery) -> UUID:
        """Save a query record to PostgreSQL."""
        acp_query = query

        insert_query = sql.SQL("""
            INSERT INTO queries (
                query_id, timestamp, prompt_id,
                openai_websearch_tool_user_location_city,
                openai_websearch_tool_user_location_country,
                openai_websearch_tool_user_location_region,
                openai_websearch_tool_user_location_timezone,
                openai_websearch_tool_search_context_size,
                openai_created_at, openai_status, openai_error,
                openai_incomplete_details, openai_instructions,
                openai_model, openai_temperature,
                created_at, updated_at
            ) VALUES (
                %(query_id)s, %(timestamp)s, %(prompt_id)s,
                %(openai_websearch_tool_user_location_city)s,
                %(openai_websearch_tool_user_location_country)s,
                %(openai_websearch_tool_user_location_region)s,
                %(openai_websearch_tool_user_location_timezone)s,
                %(openai_websearch_tool_search_context_size)s,
                %(openai_created_at)s, %(openai_status)s, %(openai_error)s,
                %(openai_incomplete_details)s, %(openai_instructions)s,
                %(openai_model)s, %(openai_temperature)s,
                %(created_at)s, %(updated_at)s
            )
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(insert_query, acp_query.to_db_dict())
                conn.commit()
                logger.debug(f"Saved query with ID: {acp_query.query_id}")
                return acp_query.query_id
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save query: {e}")
            raise

    def get_query_by_id(self, query_id: UUID | str) -> dict[str, Any] | None:
        """Retrieve a query by its ID."""
        select_query = sql.SQL("SELECT * FROM queries WHERE query_id = %s")

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (query_id,))
            result = cursor.fetchone()
            return dict(result) if result else None


class PostgreSQLRecommendationRepository(PostgreSQLBase, RecommendationRepository):
    """PostgreSQL implementation for saving recommendations."""

    def save_recommendation(self, recommendation: Recommendation) -> UUID:
        """Save a single recommendation record to PostgreSQL."""
        insert_query = sql.SQL("""
            INSERT INTO recommendations (
                recommendation_id, query_id, rank, product_model,
                product_brand_id, product_id, product_link, reason,
                created_at, updated_at
            ) VALUES (
                %(recommendation_id)s, %(query_id)s, %(rank)s, %(product_model)s,
                %(product_brand_id)s, %(product_id)s, %(product_link)s, %(reason)s,
                %(created_at)s, %(updated_at)s
            )
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(insert_query, recommendation.to_db_dict())
                conn.commit()
                logger.debug(f"Saved recommendation with ID: {recommendation.recommendation_id}")
                return recommendation.recommendation_id
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save recommendation: {e}")
            raise

    def save_recommendations(self, recommendations: list[Recommendation]) -> list[UUID]:
        """Save multiple recommendation records to PostgreSQL."""
        if not recommendations:
            return []

        insert_query = sql.SQL("""
            INSERT INTO recommendations (
                recommendation_id, query_id, rank, product_model,
                product_brand_id, product_id, product_link, reason,
                created_at, updated_at
            ) VALUES (
                %(recommendation_id)s, %(query_id)s, %(rank)s, %(product_model)s,
                %(product_brand_id)s, %(product_id)s, %(product_link)s, %(reason)s,
                %(created_at)s, %(updated_at)s
            )
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                recommendation_data = [rec.to_db_dict() for rec in recommendations]
                cursor.executemany(insert_query, recommendation_data)
                conn.commit()
                recommendation_ids = [rec.recommendation_id for rec in recommendations]
                logger.debug(f"Saved {len(recommendations)} recommendations")
                return recommendation_ids
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save recommendations: {e}")
            raise

    def get_recommendation_by_id(self, recommendation_id: UUID | str) -> dict[str, Any] | None:
        """Retrieve a recommendation by its ID."""
        select_query = sql.SQL("SELECT * FROM recommendations WHERE recommendation_id = %s")

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (recommendation_id,))
            result = cursor.fetchone()
            return dict(result) if result else None

    def get_recommendations_by_query_id(self, query_id: UUID | str) -> list[dict[str, Any]]:
        """Retrieve all recommendations for a query, ordered by rank."""
        select_query = sql.SQL("""
            SELECT * FROM recommendations 
            WHERE query_id = %s 
            ORDER BY rank ASC
        """)

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (query_id,))
            results = cursor.fetchall()
            return [dict(result) for result in results]


class PostgreSQLAnnotationRepository(PostgreSQLBase, AnnotationRepository):
    """PostgreSQL implementation for saving annotations."""

    def save_annotation(self, annotation: Annotation) -> UUID:
        """Save a single annotation record to PostgreSQL."""
        insert_query = sql.SQL("""
            INSERT INTO annotations (
                annotation_id, query_id, title, url,
                start_index, end_index, recommendation_ranks,
                created_at, updated_at
            ) VALUES (
                %(annotation_id)s, %(query_id)s, %(title)s, %(url)s,
                %(start_index)s, %(end_index)s, %(recommendation_ranks)s,
                %(created_at)s, %(updated_at)s
            )
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(insert_query, annotation.to_db_dict())
                conn.commit()
                logger.debug(f"Saved annotation with ID: {annotation.annotation_id}")
                return annotation.annotation_id
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save annotation: {e}")
            raise

    def save_annotations(self, annotations: list[Annotation]) -> list[UUID]:
        """Save multiple annotation records to PostgreSQL."""
        if not annotations:
            return []

        insert_query = sql.SQL("""
            INSERT INTO annotations (
                annotation_id, query_id, title, url,
                start_index, end_index, recommendation_ranks,
                created_at, updated_at
            ) VALUES (
                %(annotation_id)s, %(query_id)s, %(title)s, %(url)s,
                %(start_index)s, %(end_index)s, %(recommendation_ranks)s,
                %(created_at)s, %(updated_at)s
            )
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                annotation_data = [ann.to_db_dict() for ann in annotations]
                cursor.executemany(insert_query, annotation_data)
                conn.commit()
                annotation_ids = [ann.annotation_id for ann in annotations]
                logger.debug(f"Saved {len(annotations)} annotations")
                return annotation_ids
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save annotations: {e}")
            raise

    def get_annotation_by_id(self, annotation_id: UUID | str) -> dict[str, Any] | None:
        """Retrieve an annotation by its ID."""
        select_query = sql.SQL("SELECT * FROM annotations WHERE annotation_id = %s")

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (annotation_id,))
            result = cursor.fetchone()
            return dict(result) if result else None

    def get_annotations_by_query_id(self, query_id: UUID | str) -> list[dict[str, Any]]:
        """Retrieve all annotations for a query, ordered by start_index."""
        select_query = sql.SQL("""
            SELECT * FROM annotations 
            WHERE query_id = %s 
            ORDER BY start_index ASC
        """)

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (query_id,))
            results = cursor.fetchall()
            return [dict(result) for result in results]



class PostgreSQLSourceRepository(PostgreSQLBase, SourceRepository):
    """PostgreSQL implementation for saving sources."""

    def save_source(self, source: Source) -> UUID:
        """Save a single source record to PostgreSQL."""
        insert_query = sql.SQL("""
            INSERT INTO sources (
                source_id, query_id, source_position, url,
                created_at, updated_at
            ) VALUES (
                %(source_id)s, %(query_id)s, %(source_position)s, %(url)s,
                %(created_at)s, %(updated_at)s
            )
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(insert_query, source.to_db_dict())
                conn.commit()
                logger.debug(f"Saved source with ID: {source.source_id}")
                return source.source_id
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save source: {e}")
            raise

    def save_sources(self, sources: list[Source]) -> list[UUID]:
        """Save multiple source records to PostgreSQL."""
        if not sources:
            return []

        insert_query = sql.SQL("""
            INSERT INTO sources (
                source_id, query_id, source_position, url,
                created_at, updated_at
            ) VALUES (
                %(source_id)s, %(query_id)s, %(source_position)s, %(url)s,
                %(created_at)s, %(updated_at)s
            )
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                source_data = [src.to_db_dict() for src in sources]
                cursor.executemany(insert_query, source_data)
                conn.commit()
                source_ids = [src.source_id for src in sources]
                logger.debug(f"Saved {len(sources)} sources")
                return source_ids
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save sources: {e}")
            raise

    def get_source_by_id(self, source_id: UUID | str) -> dict[str, Any] | None:
        """Retrieve a source by its ID."""
        select_query = sql.SQL("SELECT * FROM sources WHERE source_id = %s")

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (source_id,))
            result = cursor.fetchone()
            return dict(result) if result else None

    def get_sources_by_query_id(self, query_id: UUID | str) -> list[dict[str, Any]]:
        """Retrieve all sources for a query, ordered by position."""
        select_query = sql.SQL("""
            SELECT * FROM sources 
            WHERE query_id = %s 
            ORDER BY source_position ASC
        """)

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (query_id,))
            results = cursor.fetchall()
            return [dict(result) for result in results]


class PostgreSQLBrandRepository(PostgreSQLBase, BrandRepository):
    """PostgreSQL implementation for brand operations."""

    def _slugify(self, text: str) -> str:
        """Create URL-friendly slug from text."""
        import re

        if not text or not text.strip():
            raise ValueError("Cannot create slug from empty text")

        # Convert to lowercase, remove special chars, replace spaces with hyphens
        slug = re.sub(r'[^a-zA-Z0-9\s]', '', text.strip().lower())
        slug = re.sub(r'\s+', '-', slug)
        slug = re.sub(r'-+', '-', slug)  # Multiple hyphens to single
        slug = slug.strip('-')  # Remove leading/trailing hyphens

        if not slug:
            raise ValueError(f"Cannot create valid slug from text: '{text}' (results in empty slug)")

        return slug

    def find_or_create_by_name(self, brand_name: str) -> Brand:
        """Find an existing brand by name or create a new one."""
        if not brand_name or not brand_name.strip():
            raise ValueError("Brand name cannot be empty or None")

        # Try to find existing brand
        brand = self.find_brand_by_name(brand_name)
        if brand:
            return brand

        # Create new brand
        return self._create_brand(brand_name)

    def find_brand_by_name(self, brand_name: str) -> Brand | None:
        """Search for existing brand by various name matching strategies."""
        search_queries = [
            # Exact match (case-insensitive)
            sql.SQL("SELECT * FROM brand WHERE LOWER(name) = LOWER(%s) LIMIT 1"),
            # Trimmed match
            sql.SQL("SELECT * FROM brand WHERE LOWER(TRIM(name)) = LOWER(TRIM(%s)) LIMIT 1"),
            # Alternative names match
            sql.SQL("""
                SELECT * FROM brand 
                WHERE %s = ANY(
                    SELECT LOWER(TRIM(unnest(alternative_names)))
                ) LIMIT 1
            """)
        ]
        
        conn = self._get_connection()
        with conn.cursor() as cursor:
            for query in search_queries:
                cursor.execute(query, (brand_name.strip(),))
                result = cursor.fetchone()
                if result:
                    return Brand(**dict(result))

        return None

    def _create_brand(self, brand_name: str) -> Brand:
        """Create a new brand record."""
        slug = self._slugify(brand_name)

        insert_query = sql.SQL("""
            INSERT INTO brand (name, slug, alternative_names, created_at, updated_at)
            VALUES (%s, %s, %s, NOW(), NOW())
            RETURNING *
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(insert_query, (brand_name, slug, []))
                result = cursor.fetchone()
                conn.commit()
                brand = Brand(**dict(result))
                logger.info(f"Created new brand: {brand_name} (ID: {brand.id}, slug: {slug})")
                return brand
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to create brand: {e}")
            raise

    def get_brand_by_id(self, brand_id: int) -> Brand | None:
        """Retrieve a brand by its ID."""
        select_query = sql.SQL("SELECT * FROM brand WHERE id = %s")

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (brand_id,))
            result = cursor.fetchone()
            return Brand(**dict(result)) if result else None

    def get_brand_by_slug(self, slug: str) -> Brand | None:
        """Retrieve a brand by its slug."""
        select_query = sql.SQL("SELECT * FROM brand WHERE slug = %s")

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (slug,))
            result = cursor.fetchone()
            return Brand(**dict(result)) if result else None

    def check_brand_alternative_name(self, brand_id: int, alternative_name: str) -> bool:
        """Check if an alternative name already exists for a specific brand."""
        check_query = sql.SQL("""
            SELECT COUNT(*) FROM brand 
            WHERE id = %s 
            AND %s = ANY(alternative_names)
        """)

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(check_query, (brand_id, alternative_name))
            result = cursor.fetchone()
            count = result['count']
            return count > 0

    def add_alternative_name(self, brand_id: int, alternative_name: str) -> bool:
        """Add an alternative name to a brand if it doesn't already exist."""
        # Check if name already exists for this specific brand
        if self.check_brand_alternative_name(brand_id, alternative_name):
            logger.debug(f"Alternative name '{alternative_name}' already exists for brand {brand_id}")
            return False

        logger.debug(f"Proceding to add alternative name '{alternative_name}' to brand {brand_id}")
        # Add to alternative names
        update_query = sql.SQL("""
            UPDATE brand 
            SET alternative_names = array_append(
                COALESCE(alternative_names, ARRAY[]::text[]), 
                %s
            ),
            updated_at = NOW()
            WHERE id = %s
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(update_query, (alternative_name, brand_id))
                conn.commit()
                logger.debug(f"Added alternative name '{alternative_name}' to brand {brand_id}")
                return True
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to add alternative name: {e}")
            raise

    def delete_brand(self, brand_id: int):
        """Delete a brand record."""
        delete_query = sql.SQL("DELETE FROM brand WHERE id = %s")

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(delete_query, (brand_id,))
                conn.commit()
                logger.info(f"Deleted brand {brand_id}")
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to delete brand: {e}")
            raise

    def get_all_brands(self) -> list[Brand]:
        """Retrieve all brands from the database."""
        select_query = sql.SQL("SELECT * FROM brand ORDER BY name")

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query)
            results = cursor.fetchall()
            return [Brand(**dict(result)) for result in results]


class PostgreSQLPromptRepository(PostgreSQLBase, PromptRepository):
    """PostgreSQL implementation for saving prompts."""

    def save_prompt(self, prompt: Prompt) -> UUID:
        """Save a single prompt record to PostgreSQL."""
        insert_query = sql.SQL("""
            INSERT INTO prompts (
                prompt_id, attribute, attribute_value, prompt,
                created_at, updated_at
            ) VALUES (
                %(prompt_id)s, %(attribute)s, %(attribute_value)s, %(prompt)s,
                %(created_at)s, %(updated_at)s
            )
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(insert_query, prompt.to_db_dict())
                conn.commit()
                logger.debug(f"Saved prompt with ID: {prompt.prompt_id}")
                return prompt.prompt_id
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save prompt: {e}")
            raise

    def save_prompts(self, prompts: list[Prompt]) -> list[UUID]:
        """Save multiple prompt records to PostgreSQL."""
        if not prompts:
            return []

        insert_query = sql.SQL("""
            INSERT INTO prompts (
                prompt_id, attribute, attribute_value, prompt,
                created_at, updated_at
            ) VALUES (
                %(prompt_id)s, %(attribute)s, %(attribute_value)s, %(prompt)s,
                %(created_at)s, %(updated_at)s
            )
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                prompt_data = [prmt.to_db_dict() for prmt in prompts]
                cursor.executemany(insert_query, prompt_data)
                conn.commit()
                prompt_ids = [prmt.prompt_id for prmt in prompts]
                logger.debug(f"Saved {len(prompts)} prompts")
                return prompt_ids
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save prompts: {e}")
            raise

    def get_prompt_by_id(self, prompt_id: UUID | str) -> Prompt | None:
        """Retrieve a prompt by its ID."""
        select_query = sql.SQL("SELECT * FROM prompts WHERE prompt_id = %s")

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (prompt_id,))
            result = cursor.fetchone()
            if result:
                return Prompt(**dict(result))
            return None

    def get_prompts_by_attribute(self, attribute: str) -> list[dict[str, Any]]:
        """Retrieve all prompts for a given attribute."""
        select_query = sql.SQL("""
            SELECT * FROM prompts
            WHERE attribute = %s
            ORDER BY created_at DESC
        """)

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (attribute,))
            results = cursor.fetchall()
            return [dict(result) for result in results]

    def get_all_prompts(self) -> list[Prompt]:
        """Retrieve all prompts from the database."""
        select_query = sql.SQL("""
            SELECT * FROM prompts
            ORDER BY created_at DESC
        """)

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query)
            results = cursor.fetchall()
            return [Prompt(**dict(result)) for result in results]


class PostgreSQLProductRepository(PostgreSQLBase, ProductRepository):
    """PostgreSQL implementation for product operations."""


    def save_product(self, product: Product) -> int:
        """Save a product record to PostgreSQL."""
        insert_query = sql.SQL("""
            INSERT INTO product (
                slug, name, alternative_names, brand_id, created_at, updated_at
            ) VALUES (
                %(slug)s, %(name)s, %(alternative_names)s, %(brand_id)s, %(created_at)s, %(updated_at)s
            )
            RETURNING id
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(insert_query, product.to_db_dict())
                result = cursor.fetchone()
                conn.commit()
                product_id = result['id']
                logger.debug(f"Saved product with ID: {product_id}")
                return product_id
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save product: {e}")
            raise

    def get_product_by_slug(self, slug: str, brand_id: int) -> Product | None:
        """Retrieve a product by exact slug and brand ID."""
        select_query = sql.SQL("""
            SELECT * FROM product 
            WHERE slug = %s AND brand_id = %s
        """)

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (slug.lower(), brand_id))
            result = cursor.fetchone()
            if result:
                return Product(**dict(result))
            return None

    def find_product_by_name(self, normalized_name: str, brand: 'Brand') -> Product | None:
        """
        Find a product by normalized name using smart matching.
        
        This method expects the name to already be normalized and applies multiple search strategies:
        1. Exact slug match (fast, indexed)
        2. Exact name match (case-insensitive)
        3. Alternative names match (case-insensitive)
        4. Comparison against all stored names for the brand
        """
        # Generate slug from the already normalized name
        slug_input = Product.generate_slug(normalized_name)
        
        conn = self._get_connection()
        with conn.cursor() as cursor:
            # Strategy 1: Try exact slug match (fastest)
            cursor.execute("""
                SELECT * FROM product 
                WHERE slug = %s AND brand_id = %s
            """, (slug_input, brand.id))
            result = cursor.fetchone()
            if result:
                return Product(**dict(result))
            
            # Strategy 2: Try exact name match (case-insensitive)
            cursor.execute("""
                SELECT * FROM product 
                WHERE LOWER(name) = %s AND brand_id = %s
            """, (normalized_name.lower(), brand.id))
            result = cursor.fetchone()
            if result:
                return Product(**dict(result))
            
            # Strategy 3: Try alternative names match (case-insensitive)
            cursor.execute("""
                SELECT * FROM product 
                WHERE brand_id = %s AND EXISTS (
                    SELECT 1 FROM unnest(alternative_names) AS alt_name 
                    WHERE LOWER(alt_name) = %s
                )
            """, (brand.id, normalized_name.lower()))
            result = cursor.fetchone()
            if result:
                return Product(**dict(result))
            
            # Strategy 4: Get all products for the brand and use Product model comparison
            cursor.execute("""
                SELECT * FROM product 
                WHERE brand_id = %s
            """, (brand.id,))
            results = cursor.fetchall()
            
            # Use Product model methods for comparison
            for result in results:
                product = Product(**dict(result))
                if product.matches_any_name(normalized_name, brand.name):
                    return product
            
            return None

    def add_alternative_name(self, product_id: int, alternative_name: str) -> bool:
        """
        Add an alternative name to a product if it doesn't already exist.
        Expects the alternative_name to already be normalized.
        """
        normalized_alt_name = alternative_name
        
        if not normalized_alt_name:
            return False  # Empty after normalization
        
        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                # Check if alternative name already exists for this product (case-insensitive)
                cursor.execute("""
                    SELECT 1 FROM product 
                    WHERE id = %s AND EXISTS (
                        SELECT 1 FROM unnest(alternative_names) AS alt_name 
                        WHERE LOWER(alt_name) = %s
                    )
                """, (product_id, normalized_alt_name.lower()))
                
                if cursor.fetchone():
                    return False  # Already exists
                
                # Add the normalized alternative name
                cursor.execute("""
                    UPDATE product 
                    SET alternative_names = array_append(alternative_names, %s),
                        updated_at = NOW()
                    WHERE id = %s
                """, (normalized_alt_name, product_id))
                
                conn.commit()
                logger.debug(f"Added alternative name '{normalized_alt_name}' to product {product_id}")
                return True
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to add alternative name: {e}")
            raise
