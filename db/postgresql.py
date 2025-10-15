"""
PostgreSQL implementation for saving queries.
"""

import os
import logging
from typing import Optional, Any, Dict
from datetime import datetime

import psycopg2
import psycopg2.extras
from psycopg2 import sql

from .interfaces import QueryRepository
from .models import ACPQuery


logger = logging.getLogger(__name__)


class PostgreSQLQueryRepository(QueryRepository):
    """PostgreSQL implementation for saving queries."""
    
    def __init__(self, connection_string: Optional[str] = None):
        self.connection_string = connection_string or self._build_connection_string()
        self._connection: Optional[psycopg2.extensions.connection] = None
    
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
    
    def get_query_by_id(self, query_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a query by its ID."""
        select_query = sql.SQL("SELECT * FROM acp_queries_openai WHERE query_id = %s")
        
        conn = self._get_connection()
        with conn.cursor() as cursor:
            cursor.execute(select_query, (query_id,))
            result = cursor.fetchone()
            return dict(result) if result else None
    
    def close(self):
        """Close the database connection."""
        if self._connection and not self._connection.closed:
            self._connection.close()