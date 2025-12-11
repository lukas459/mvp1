"""
Database interfaces following SOLID principles.
"""

from abc import ABC, abstractmethod
from typing import Any, Union
from uuid import UUID


class QueryRepository(ABC):
    """Abstract repository for query operations."""

    @abstractmethod
    def save_query(self, query: 'ACPQuery') -> UUID:
        """
        Save a query record to the database.
        
        Args:
            query: ACPQuery model instance
            
        Returns:
            The ID of the saved query
        """
        pass

    @abstractmethod
    def get_query_by_id(self, query_id: UUID | str) -> dict[str, Any] | None:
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
    def save_recommendation(self, recommendation: 'Recommendation') -> UUID:
        """
        Save a recommendation record to the database.
        
        Args:
            recommendation: Recommendation model instance
            
        Returns:
            The ID of the saved recommendation
        """
        pass

    @abstractmethod
    def save_recommendations(self, recommendations: list['Recommendation']) -> list[UUID]:
        """
        Save multiple recommendation records to the database.
        
        Args:
            recommendations: List of Recommendation model instances
            
        Returns:
            List of IDs of the saved recommendations
        """
        pass

    @abstractmethod
    def get_recommendation_by_id(self, recommendation_id: UUID | str) -> dict[str, Any] | None:
        """
        Retrieve a recommendation by its ID.
        
        Args:
            recommendation_id: The unique identifier for the recommendation
            
        Returns:
            Recommendation data dictionary or None if not found
        """
        pass

    @abstractmethod
    def get_recommendations_by_query_id(self, query_id: UUID | str) -> list[dict[str, Any]]:
        """
        Retrieve all recommendations for a query.
        
        Args:
            query_id: The unique identifier for the query
            
        Returns:
            List of recommendation data dictionaries
        """
        pass


class AnnotationRepository(ABC):
    """Abstract repository for annotation operations."""

    @abstractmethod
    def save_annotation(self, annotation: 'Annotation') -> UUID:
        """
        Save an annotation record to the database.
        
        Args:
            annotation: Annotation model instance
            
        Returns:
            The ID of the saved annotation
        """
        pass

    @abstractmethod
    def save_annotations(self, annotations: list['Annotation']) -> list[UUID]:
        """
        Save multiple annotation records to the database.
        
        Args:
            annotations: List of Annotation model instances
            
        Returns:
            List of IDs of the saved annotations
        """
        pass

    @abstractmethod
    def get_annotation_by_id(self, annotation_id: UUID | str) -> dict[str, Any] | None:
        """
        Retrieve an annotation by its ID.
        
        Args:
            annotation_id: The unique identifier for the annotation
            
        Returns:
            Annotation data dictionary or None if not found
        """
        pass

    @abstractmethod
    def get_annotations_by_query_id(self, query_id: UUID | str) -> list[dict[str, Any]]:
        """
        Retrieve all annotations for a query.
        
        Args:
            query_id: The unique identifier for the query
            
        Returns:
            List of annotation data dictionaries
        """
        pass


class SourceRepository(ABC):
    """Abstract repository for source operations."""

    @abstractmethod
    def save_source(self, source: 'Source') -> UUID:
        """
        Save a source record to the database.
        
        Args:
            source: Source model instance
            
        Returns:
            The ID of the saved source
        """
        pass

    @abstractmethod
    def save_sources(self, sources: list['Source']) -> list[UUID]:
        """
        Save multiple source records to the database.
        
        Args:
            sources: List of Source model instances
            
        Returns:
            List of IDs of the saved sources
        """
        pass

    @abstractmethod
    def get_source_by_id(self, source_id: UUID | str) -> dict[str, Any] | None:
        """
        Retrieve a source by its ID.
        
        Args:
            source_id: The unique identifier for the source
            
        Returns:
            Source data dictionary or None if not found
        """
        pass

    @abstractmethod
    def get_sources_by_query_id(self, query_id: UUID | str) -> list[dict[str, Any]]:
        """
        Retrieve all sources for a query.
        
        Args:
            query_id: The unique identifier for the query
            
        Returns:
            List of source data dictionaries
        """
        pass


class BrandRepository(ABC):
    """Abstract repository for brand operations."""

    @abstractmethod
    def find_or_create_by_name(self, brand_name: str) -> 'Brand':
        """
        Find an existing brand by name or create a new one.
        
        This method tries to match the brand_name against:
        1. Exact name match (case-insensitive)
        2. Trimmed name match 
        3. Alternative names match
        
        If no match is found, creates a new brand with a generated slug.
        
        Args:
            brand_name: The brand name to search for or create
            
        Returns:
            The Brand model instance of the found or created brand
            
        Raises:
            ValueError: If brand_name is None, empty, or results in invalid slug
        """
        pass

    @abstractmethod
    def find_brand_by_name(self, brand_name: str) -> Union['Brand', None]:
        """
        Search for existing brand by name matching strategies.
        
        This method tries to match the brand_name against:
        1. Exact name match (case-insensitive)
        2. Trimmed name match 
        3. Alternative names match
        
        Args:
            brand_name: The brand name to search for
            
        Returns:
            Brand model instance or None if not found
        """
        pass

    @abstractmethod
    def get_brand_by_id(self, brand_id: int) -> Union['Brand', None]:
        """
        Retrieve a brand by its ID.
        
        Args:
            brand_id: The unique identifier for the brand
            
        Returns:
            Brand model instance or None if not found
        """
        pass

    @abstractmethod
    def get_brand_by_slug(self, slug: str) -> Union['Brand', None]:
        """
        Retrieve a brand by its slug.
        
        Args:
            slug: The URL-friendly identifier for the brand
            
        Returns:
            Brand model instance or None if not found
        """
        pass

    @abstractmethod
    def check_brand_alternative_name(self, brand_id: int, alternative_name: str) -> bool:
        """
        Check if an alternative name already exists for a specific brand.
        
        Args:
            brand_id: The brand ID to check
            alternative_name: The alternative name to check
            
        Returns:
            True if the alternative name already exists for this brand
        """
        pass

    @abstractmethod
    def add_alternative_name(self, brand_id: int, alternative_name: str) -> bool:
        """
        Add an alternative name to a brand if it doesn't already exist.
        
        Args:
            brand_id: The brand ID to add alternative name to
            alternative_name: The alternative name to add
            
        Returns:
            True if added, False if name already exists for this brand
        """
        pass

    @abstractmethod
    def delete_brand(self, brand_id: int):
        """
        Delete a brand record.
        
        Args:
            brand_id: The brand ID to delete
            
        Raises:
            Exception: If deletion fails
        """
        pass


class ProductRepository(ABC):
    """Abstract repository for product operations."""

    @abstractmethod
    def save_product(self, product: 'Product') -> int:
        """
        Save a product record to the database.
        
        Args:
            product: Product model instance
            
        Returns:
            The ID of the saved product
        """
        pass

    @abstractmethod
    def get_product_by_slug(self, slug: str, brand: 'Brand') -> Union['Product', None]:
        """
        Retrieve a product by exact slug and brand.
        
        Args:
            slug: The exact normalized product slug
            brand: The Brand model instance containing ID and name
            
        Returns:
            Product model instance or None if not found
        """
        pass

    @abstractmethod
    def find_product_by_name(self, normalized_name: str, brand: 'Brand') -> Union['Product', None]:
        """
        Find a product by normalized name using smart matching.
        
        This method expects the name to already be normalized (brand name removed,
        parentheses stripped, gender terms removed, etc.) and searches across:
        1. Exact slug match (generated from normalized name)
        2. Exact name match (case-insensitive)
        3. Alternative names match
        4. Normalized comparison of input against all stored names
        
        Args:
            normalized_name: The already normalized product name to search for
            brand: The Brand model instance containing ID and name
            
        Returns:
            Product model instance or None if not found
        """
        pass

    @abstractmethod
    def add_alternative_name(self, product_id: int, alternative_name: str) -> bool:
        """
        Add an alternative name to a product if it doesn't already exist.
        
        Args:
            product_id: The product ID to add alternative name to
            alternative_name: The alternative name to add
            
        Returns:
            True if added, False if name already exists for this product
        """
        pass


class PromptRepository(ABC):
    """Abstract repository for prompt operations."""

    @abstractmethod
    def save_prompt(self, prompt: 'Prompt') -> UUID:
        """
        Save a prompt record to the database.
        
        Args:
            prompt: Prompt model instance
            
        Returns:
            The ID of the saved prompt
        """
        pass

    @abstractmethod
    def save_prompts(self, prompts: list['Prompt']) -> list[UUID]:
        """
        Save multiple prompt records to the database.
        
        Args:
            prompts: List of Prompt model instances
            
        Returns:
            List of IDs of the saved prompts
        """
        pass

    @abstractmethod
    def get_prompt_by_id(self, prompt_id: UUID | str) -> dict[str, Any] | None:
        """
        Retrieve a prompt by its ID.
        
        Args:
            prompt_id: The unique identifier for the prompt
            
        Returns:
            Prompt data dictionary or None if not found
        """
        pass

    @abstractmethod
    def get_prompts_by_attribute(self, attribute: str) -> list[dict[str, Any]]:
        """
        Retrieve all prompts for a given attribute.

        Args:
            attribute: The product attribute to filter by

        Returns:
            List of prompt data dictionaries
        """
        pass

    @abstractmethod
    def get_all_prompts(self) -> list[dict[str, Any]]:
        """
        Retrieve all prompts from the database.

        Returns:
            List of prompt data dictionaries
        """
        pass
