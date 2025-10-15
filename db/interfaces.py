"""
Database interfaces following SOLID principles.
"""

from abc import ABC, abstractmethod
from typing import Optional, Any, Dict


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
    def get_query_by_id(self, query_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a query by its ID.
        
        Args:
            query_id: The unique identifier for the query
            
        Returns:
            Query data dictionary or None if not found
        """
        pass