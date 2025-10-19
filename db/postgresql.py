"""
PostgreSQL implementation for saving queries.
"""

import logging
import os
from typing import Any

import psycopg2
import psycopg2.extras
from psycopg2 import sql

from .interfaces import QueryRepository, RecommendationRepository
from .models import ACPQuery, Recommendation

logger = logging.getLogger(__name__)


class PostgreSQLBase:
    """Base class for PostgreSQL repositories with shared connection logic."""

    def __init__(self, connection_string: str | None = None):
        self.connection_string = connection_string or self._build_connection_string()
        self._connection: psycopg2.extensions.connection | None = None

    def _build_connection_string(self) -> str:
        """Build connection string from environment variables."""
        host = os.getenv('POSTGRES_HOST', 'localhost')
        port = os.getenv('POSTGRES_PORT', '5432')
        database = os.getenv('POSTGRES_DB', 'data_ai_pipelines')
        user = os.getenv('POSTGRES_USER', 'postgres')
        password = os.getenv('POSTGRES_PASSWORD', 'postgres')

        return f"postgresql://{user}:{password}@{host}:{port}/{database}"

    def _get_connection(self) -> psycopg2.extensions.connection:
        """Get or create database connection."""
        if not self._connection or self._connection.closed:
            self._connection = psycopg2.connect(
                self.connection_string,
                cursor_factory=psycopg2.extras.RealDictCursor
            )
        return self._connection

    def close(self):
        """Close the database connection."""
        if self._connection and not self._connection.closed:
            self._connection.close()


class PostgreSQLQueryRepository(PostgreSQLBase, QueryRepository):
    """PostgreSQL implementation for saving queries."""

    def save_query(self, query: ACPQuery) -> str:
        """Save a query record to PostgreSQL."""
        acp_query = query

        insert_query = sql.SQL("""
            INSERT INTO acp_queries_openai (
                query_id, timestamp, user_query,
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
                %(query_id)s, %(timestamp)s, %(user_query)s,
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
                logger.info(f"Saved query with ID: {acp_query.query_id}")
                return acp_query.query_id
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save query: {e}")
            raise

    def get_query_by_id(self, query_id: str) -> dict[str, Any] | None:
        """Retrieve a query by its ID."""
        select_query = sql.SQL("SELECT * FROM acp_queries_openai WHERE query_id = %s")

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (query_id,))
            result = cursor.fetchone()
            return dict(result) if result else None


class PostgreSQLRecommendationRepository(PostgreSQLBase, RecommendationRepository):
    """PostgreSQL implementation for saving recommendations."""

    def save_recommendation(self, recommendation: Recommendation) -> str:
        """Save a single recommendation record to PostgreSQL."""
        insert_query = sql.SQL("""
            INSERT INTO recommendations (
                recommendation_id, query_id, rank, product_model,
                product_brand, product_link, reason,
                created_at, updated_at
            ) VALUES (
                %(recommendation_id)s, %(query_id)s, %(rank)s, %(product_model)s,
                %(product_brand)s, %(product_link)s, %(reason)s,
                %(created_at)s, %(updated_at)s
            )
        """)

        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(insert_query, recommendation.to_db_dict())
                conn.commit()
                logger.info(f"Saved recommendation with ID: {recommendation.recommendation_id}")
                return recommendation.recommendation_id
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save recommendation: {e}")
            raise

    def save_recommendations(self, recommendations: list[Recommendation]) -> list[str]:
        """Save multiple recommendation records to PostgreSQL."""
        if not recommendations:
            return []

        insert_query = sql.SQL("""
            INSERT INTO recommendations (
                recommendation_id, query_id, rank, product_model,
                product_brand, product_link, reason,
                created_at, updated_at
            ) VALUES (
                %(recommendation_id)s, %(query_id)s, %(rank)s, %(product_model)s,
                %(product_brand)s, %(product_link)s, %(reason)s,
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
                logger.info(f"Saved {len(recommendations)} recommendations")
                return recommendation_ids
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save recommendations: {e}")
            raise

    def get_recommendation_by_id(self, recommendation_id: str) -> dict[str, Any] | None:
        """Retrieve a recommendation by its ID."""
        select_query = sql.SQL("SELECT * FROM recommendations WHERE recommendation_id = %s")

        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (recommendation_id,))
            result = cursor.fetchone()
            return dict(result) if result else None

    def get_recommendations_by_query_id(self, query_id: str) -> list[dict[str, Any]]:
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
