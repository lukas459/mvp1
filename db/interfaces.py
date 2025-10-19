"""
Database interfaces following SOLID principles.
"""

from abc import ABC, abstractmethod
from typing import Any


class QueryRepository(ABC):
    """Abstract repository for query operations."""

    @abstractmethod
    def save_query(self, query: 'ACPQuery') -> str:
        """
        Save a query record to the database.
        
        Args:
            query: ACPQuery model instance
            
        Returns:
            The ID of the saved query
        """
        pass

    @abstractmethod
    def get_query_by_id(self, query_id: str) -> dict[str, Any] | None:
        """
        Retrieve a query by its ID.
        
        Args:
            query_id: The unique identifier for the query
            
        Returns:
            Query data dictionary or None if not found
        """
        pass


class RecommendationRepository(ABC):
    """Abstract repository for recommendation operations."""

    @abstractmethod
    def save_recommendation(self, recommendation: 'Recommendation') -> str:
        """
        Save a recommendation record to the database.
        
        Args:
            recommendation: Recommendation model instance
            
        Returns:
            The ID of the saved recommendation
        """
        pass

    @abstractmethod
    def save_recommendations(self, recommendations: list['Recommendation']) -> list[str]:
        """
        Save multiple recommendation records to the database.
        
        Args:
            recommendations: List of Recommendation model instances
            
        Returns:
            List of IDs of the saved recommendations
        """
        pass

    @abstractmethod
    def get_recommendation_by_id(self, recommendation_id: str) -> dict[str, Any] | None:
        """
        Retrieve a recommendation by its ID.
        
        Args:
            recommendation_id: The unique identifier for the recommendation
            
        Returns:
            Recommendation data dictionary or None if not found
        """
        pass

    @abstractmethod
    def get_recommendations_by_query_id(self, query_id: str) -> list[dict[str, Any]]:
        """
        Retrieve all recommendations for a query.
        
        Args:
            query_id: The unique identifier for the query
            
        Returns:
            List of recommendation data dictionaries
        """
        pass
