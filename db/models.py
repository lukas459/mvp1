"""
Database models and schemas.
"""

import time
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, ClassVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# Common model configuration used across all models
COMMON_MODEL_CONFIG = ConfigDict(
    validate_assignment=True,
    use_enum_values=True,
    extra="forbid",
    str_strip_whitespace=True
)


def uuid_field(description: str, **kwargs) -> Field:
    """Factory function for UUID fields with consistent validation."""
    return Field(..., description=description, **kwargs)


def uuid_validator(field_name: str):
    """Factory function for UUID validators."""
    @field_validator(field_name)
    @classmethod
    def validate_uuid_field(cls, v: UUID | str) -> UUID:
        f"""Validate {field_name} is a valid UUID format."""
        if isinstance(v, UUID):
            return v
        try:
            return UUID(v)
        except ValueError:
            raise ValueError(f"{field_name} must be a valid UUID")
    
    return validate_uuid_field


def url_validator(field_name: str):
    """Factory function for URL validators."""
    @field_validator(field_name)
    @classmethod
    def validate_url_field(cls, v: str) -> str:
        f"""Validate {field_name} is a valid URL format."""
        if not v.startswith(('http://', 'https://')):
            raise ValueError(f"{field_name} must be a valid URL starting with http:// or https://")
        return v
    
    return validate_url_field


class AuditTimestampMixin:
    """Mixin class that provides audit timestamp functionality."""
    
    created_at: datetime = Field(default_factory=datetime.now, description="Record creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.now, description="Record last update timestamp")

    @model_validator(mode='after')
    def validate_audit_timestamps(self):
        """Validate audit timestamp relationships."""
        try:
            # Get current time
            now = datetime.now()
            
            # Convert to naive datetime for comparison if needed
            def make_naive(dt):
                if dt.tzinfo is not None:
                    return dt.replace(tzinfo=None)
                return dt
            
            created_at = make_naive(self.created_at)
            updated_at = make_naive(self.updated_at)

            # Ensure created_at is not significantly in the future (allow 1 minute tolerance)
            if (created_at - now).total_seconds() > 60:
                raise ValueError("created_at cannot be in the future")

            # Ensure updated_at >= created_at
            if updated_at < created_at:
                raise ValueError("updated_at cannot be before created_at")

        except (TypeError, AttributeError):
            # If there are timezone comparison issues, skip validation
            # This maintains backward compatibility
            pass

        return self


class BaseDBModel(BaseModel, AuditTimestampMixin):
    """Base model class with common functionality for all database models."""
    
    model_config: ClassVar[ConfigDict] = COMMON_MODEL_CONFIG

    def to_db_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for database insertion."""
        return self.model_dump()

    def to_csv_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for CSV writing."""
        data = self.model_dump()
        # Convert None values to empty strings for CSV
        for key, value in data.items():
            if value is None:
                data[key] = ''
            elif isinstance(value, datetime):
                # Skip datetime fields for CSV (not in original CSV structure)
                continue

        # Remove audit fields that weren't in original CSV
        data.pop('created_at', None)
        data.pop('updated_at', None)

        return data


class ACPQuery(BaseDBModel):
    """
    Primary domain model for ACP queries.
    This is the first-class citizen - all operations flow through this model.
    """

    # Core required fields
    query_id: UUID = uuid_field("Unique identifier for the query")
    timestamp: int = Field(..., description="Unix timestamp when query was created", gt=0)
    prompt_id: UUID = uuid_field("Foreign key reference to prompts table")

    # Location and context fields
    openai_websearch_tool_user_location_city: str | None = Field(None, max_length=255)
    openai_websearch_tool_user_location_country: str | None = Field(None, max_length=10)
    openai_websearch_tool_user_location_region: str | None = Field(None, max_length=10)
    openai_websearch_tool_user_location_timezone: str | None = Field(None, max_length=255)
    openai_websearch_tool_search_context_size: str | None = Field(None, max_length=50)

    # OpenAI response fields
    openai_created_at: Decimal | None = Field(None, description="OpenAI API response created timestamp", ge=0)
    openai_status: str | None = Field(None, max_length=50, description="Status of the OpenAI request")
    openai_error: str | None = Field(None, description="Error message if any")
    openai_incomplete_details: str | None = Field(None, description="Details about incomplete response")
    openai_instructions: str | None = Field(None, description="Instructions sent to OpenAI")
    openai_model: str | None = Field(None, max_length=100, description="OpenAI model used")
    openai_temperature: Decimal | None = Field(None, description="Temperature parameter used", ge=0, le=2)

    # UUID validators
    validate_query_id = uuid_validator('query_id')
    validate_prompt_id = uuid_validator('prompt_id')

    @field_validator('openai_status')
    @classmethod
    def validate_openai_status(cls, v: str | None) -> str | None:
        """Validate openai_status is a known status."""
        if v is None:
            return v

        valid_statuses = {'completed', 'failed', 'in_progress', 'pending', 'cancelled'}
        if v.lower() not in valid_statuses:
            raise ValueError(f"openai_status must be one of: {valid_statuses}")
        return v.lower()

    @field_validator('openai_websearch_tool_user_location_country')
    @classmethod
    def validate_country_code(cls, v: str | None) -> str | None:
        """Validate country code format (ISO 3166-1 alpha-2)."""
        if v is None:
            return v
        if len(v) != 2 or not v.isalpha():
            raise ValueError("Country code must be 2 letter ISO code (e.g., 'US', 'CA')")
        return v.upper()

    @classmethod
    def create_new(
        cls,
        prompt_id: UUID | str,
        query_id: UUID | str | None = None,
        timestamp: int | None = None,
        **kwargs
    ) -> 'ACPQuery':
        """
        Factory method to create a new ACPQuery with proper defaults.
        
        Args:
            prompt_id: UUID of the prompt this query references
            query_id: Optional UUID string, generates new one if not provided
            timestamp: Optional unix timestamp, uses current time if not provided
            **kwargs: Additional fields for the query
        
        Returns:
            Validated ACPQuery instance
        """
        return cls(
            query_id=query_id or uuid.uuid4(),
            timestamp=timestamp or int(time.time()),
            prompt_id=prompt_id,
            **kwargs
        )

    @classmethod
    def from_openai_response(
        cls,
        prompt_id: UUID | str,
        web_search_config: dict[str, Any],
        openai_response: Any,
        query_id: UUID | str | None = None,
        timestamp: int | None = None
    ) -> 'ACPQuery':
        """
        Factory method to create ACPQuery from OpenAI response and config.
        
        Args:
            prompt_id: UUID of the prompt this query references
            web_search_config: Web search tool configuration
            openai_response: OpenAI API response object
            query_id: Optional UUID string
            timestamp: Optional unix timestamp
        
        Returns:
            Validated ACPQuery instance
        """
        # Extract location from config
        user_location = web_search_config.get('user_location', {})
        search_context_size = web_search_config.get('search_context_size', '')

        # Convert OpenAI response attributes safely
        def safe_decimal(value) -> Decimal | None:
            if value is None or value == '':
                return None
            try:
                return Decimal(str(value))
            except (ValueError, TypeError):
                return None

        def safe_str(value) -> str | None:
            if value is None or value == '':
                return None
            return str(value)

        return cls(
            query_id=query_id or uuid.uuid4(),
            timestamp=timestamp or int(time.time()),
            prompt_id=prompt_id,
            openai_websearch_tool_user_location_city=user_location.get('city'),
            openai_websearch_tool_user_location_country=user_location.get('country'),
            openai_websearch_tool_user_location_region=user_location.get('region'),
            openai_websearch_tool_user_location_timezone=user_location.get('timezone'),
            openai_websearch_tool_search_context_size=search_context_size,
            openai_created_at=safe_decimal(getattr(openai_response, 'created_at', None)),
            openai_status=safe_str(getattr(openai_response, 'status', None)),
            openai_error=safe_str(getattr(openai_response, 'error', None)),
            openai_incomplete_details=safe_str(getattr(openai_response, 'incomplete_details', None)),
            openai_instructions=safe_str(getattr(openai_response, 'instructions', None)),
            openai_model=safe_str(getattr(openai_response, 'model', None)),
            openai_temperature=safe_decimal(getattr(openai_response, 'temperature', None))
        )

    def to_csv_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for CSV writing."""
        data = self.model_dump()
        # Convert None values to empty strings for CSV
        for key, value in data.items():
            if value is None:
                data[key] = ''
            elif isinstance(value, datetime):
                # Skip datetime fields for CSV (not in original CSV structure)
                continue

        # Remove audit fields that weren't in original CSV
        data.pop('created_at', None)
        data.pop('updated_at', None)

        return data

    def update_status(self, status: str, error: str | None = None) -> 'ACPQuery':
        """Update the query status and return a new instance."""
        updates = {
            'openai_status': status,
            'updated_at': datetime.now()
        }
        if error is not None:
            updates['openai_error'] = error

        return self.model_copy(update=updates)


class Recommendation(BaseDBModel):
    """
    Primary domain model for product recommendations.
    This is the main entity for recommendation operations.
    """

    # Core required fields
    recommendation_id: UUID = uuid_field("Unique identifier for the recommendation")
    query_id: UUID = uuid_field("Foreign key to the query that generated this recommendation")
    rank: int = Field(..., description="Rank/position of this recommendation (1-based)", ge=1, le=100)
    product_model: str = Field(..., description="Product model name", min_length=1, max_length=500)
    product_brand_id: int = Field(..., description="Foreign key to the brand table", gt=0)
    product_id: int | None = Field(None, description="Foreign key to the product table", gt=0)
    product_link: str = Field(..., description="Link to the product", min_length=1)
    reason: str = Field(..., description="Reason for the recommendation", min_length=1)

    # Validators
    validate_recommendation_id = uuid_validator('recommendation_id')
    validate_query_id = uuid_validator('query_id')
    validate_product_link = url_validator('product_link')

    @classmethod
    def create_new(
        cls,
        query_id: UUID | str,
        rank: int,
        product_model: str,
        product_brand_id: int,
        product_link: str,
        reason: str,
        product_id: int | None = None,
        recommendation_id: UUID | str | None = None,
        **kwargs
    ) -> 'Recommendation':
        """
        Factory method to create a new Recommendation with proper defaults.
        
        Args:
            query_id: UUID of the query this recommendation belongs to
            rank: Rank/position of the recommendation
            product_model: Name of the product model
            product_brand_id: ID of the brand from the brand table
            product_link: URL link to the product
            reason: Reason for the recommendation
            product_id: Optional ID of the product from the product table
            recommendation_id: Optional UUID string, generates new one if not provided
            **kwargs: Additional fields for the recommendation
        
        Returns:
            Validated Recommendation instance
        """
        return cls(
            recommendation_id=recommendation_id or uuid.uuid4(),
            query_id=query_id,
            rank=rank,
            product_model=product_model,
            product_brand_id=product_brand_id,
            product_id=product_id,
            product_link=product_link,
            reason=reason,
            **kwargs
        )

    def to_csv_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for CSV writing."""
        data = self.model_dump()
        # Convert None values to empty strings for CSV
        for key, value in data.items():
            if value is None:
                data[key] = ''
            elif isinstance(value, datetime):
                # Skip datetime fields for CSV (not in original CSV structure)
                continue

        # Remove audit fields that weren't in original CSV
        data.pop('created_at', None)
        data.pop('updated_at', None)

        return data


class Annotation(BaseDBModel):
    """
    Primary domain model for URL annotations/citations.
    Represents web search citations found in the response.
    """

    # Core required fields
    annotation_id: UUID = uuid_field("Unique identifier for the annotation")
    query_id: UUID = uuid_field("Foreign key to the query that generated this annotation")
    title: str | None = Field(None, description="Title of the cited content", max_length=500)
    url: str = Field(..., description="URL of the citation", min_length=1)
    start_index: int = Field(..., description="Start position in the text", ge=0)
    end_index: int = Field(..., description="End position in the text", gt=0)
    recommendation_ranks: list[int] = Field(default_factory=list, description="List of recommendation ranks this annotation is associated with")

    # Validators
    validate_annotation_id = uuid_validator('annotation_id')
    validate_query_id = uuid_validator('query_id')
    validate_url = url_validator('url')

    @field_validator('recommendation_ranks')
    @classmethod
    def validate_recommendation_ranks(cls, v: list[int]) -> list[int]:
        """Validate recommendation ranks are positive integers."""
        for rank in v:
            if rank < 1:
                raise ValueError("All recommendation ranks must be positive integers")
        return v

    @model_validator(mode='after')
    def validate_indices_and_timestamps(self) -> 'Annotation':
        """Validate index relationships and call parent timestamp validation."""
        # Ensure end_index > start_index
        if self.end_index <= self.start_index:
            raise ValueError("end_index must be greater than start_index")

        # Call parent validation for timestamps
        return super().validate_audit_timestamps()

    @classmethod
    def create_new(
        cls,
        query_id: UUID | str,
        url: str,
        start_index: int,
        end_index: int,
        title: str | None = None,
        recommendation_ranks: list[int] | None = None,
        annotation_id: UUID | str | None = None,
        **kwargs
    ) -> 'Annotation':
        """
        Factory method to create a new Annotation with proper defaults.
        
        Args:
            query_id: UUID of the query this annotation belongs to
            url: URL of the citation
            start_index: Start position in the text
            end_index: End position in the text
            title: Optional title of the cited content
            recommendation_ranks: Optional list of recommendation ranks
            annotation_id: Optional UUID string, generates new one if not provided
            **kwargs: Additional fields for the annotation
        
        Returns:
            Validated Annotation instance
        """
        return cls(
            annotation_id=annotation_id or uuid.uuid4(),
            query_id=query_id,
            title=title,
            url=url,
            start_index=start_index,
            end_index=end_index,
            recommendation_ranks=recommendation_ranks or [],
            **kwargs
        )

    def to_db_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for database insertion."""
        return self.model_dump()

    def to_csv_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for CSV writing."""
        data = self.model_dump()
        # Convert None values to empty strings for CSV
        for key, value in data.items():
            if value is None:
                data[key] = ''
            elif isinstance(value, datetime):
                # Skip datetime fields for CSV
                continue
            elif isinstance(value, list):
                # Convert list to comma-separated string for CSV
                data[key] = ','.join(map(str, value)) if value else ''

        # Remove audit fields that weren't in original CSV
        data.pop('created_at', None)
        data.pop('updated_at', None)
        data.pop('annotation_id', None)  # Not in original CSV

        return data


class Source(BaseDBModel):
    """
    Primary domain model for web search sources.
    Represents URLs discovered during web search operations.
    """

    # Core required fields
    source_id: UUID = uuid_field("Unique identifier for the source")
    query_id: UUID = uuid_field("Foreign key to the query that generated this source")
    source_position: int = Field(..., description="Position/order of this source in results", ge=1)
    url: str = Field(..., description="URL of the source", min_length=1)

    # Validators
    validate_source_id = uuid_validator('source_id')
    validate_query_id = uuid_validator('query_id')
    validate_url = url_validator('url')

    @classmethod
    def create_new(
        cls,
        query_id: UUID | str,
        url: str,
        source_position: int,
        source_id: UUID | str | None = None,
        **kwargs
    ) -> 'Source':
        """
        Factory method to create a new Source with proper defaults.
        
        Args:
            query_id: UUID of the query this source belongs to
            url: URL of the source
            source_position: Position/order of this source
            source_id: Optional UUID string, generates new one if not provided
            **kwargs: Additional fields for the source
        
        Returns:
            Validated Source instance
        """
        return cls(
            source_id=source_id or uuid.uuid4(),
            query_id=query_id,
            source_position=source_position,
            url=url,
            **kwargs
        )

    def to_csv_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for CSV writing."""
        from urllib.parse import urlparse

        data = self.model_dump()

        # Parse URL to get website and path
        parsed_url = urlparse(self.url)
        website = f"{parsed_url.scheme}://{parsed_url.netloc}"

        # Build CSV dict with specific fields
        csv_data = {
            'query_id': self.query_id,
            'source_position': self.source_position,
            'website': website,
            'path': parsed_url.path,
            'url': self.url
        }

        return csv_data


class Brand(BaseDBModel):
    """
    Primary domain model for product brands.
    
    This model represents a brand with normalized naming and alternative names for deduplication.
    """

    id: int = Field(..., description="Auto-incrementing internal brand ID", ge=0)
    slug: str = Field(..., description="URL-friendly brand identifier", min_length=1, max_length=255)
    name: str = Field(..., description="Friendly brand name", min_length=1, max_length=255)
    alternative_names: list[str] = Field(default_factory=list, description="Alternative names for matching and deduplication")

    @field_validator('alternative_names', mode='before')
    @classmethod
    def handle_none_alternative_names(cls, v):
        """Handle None values from database for alternative_names."""
        return v if v is not None else []

    @field_validator('slug')
    @classmethod
    def validate_slug(cls, v: str) -> str:
        """Validate slug is URL-friendly format."""
        if not v.replace('-', '').replace('_', '').isalnum():
            raise ValueError("slug must contain only alphanumeric characters, hyphens, and underscores")
        return v.lower()

    @classmethod
    def create_new(
        cls,
        name: str,
        slug: str,
        alternative_names: list[str] | None = None,
        brand_id: int | None = None,
        **kwargs
    ) -> 'Brand':
        """
        Factory method to create a new Brand with proper defaults.
        
        Args:
            name: Friendly brand name
            slug: URL-friendly identifier
            alternative_names: Optional list of alternative names
            brand_id: Optional brand ID (for existing brands)
            **kwargs: Additional fields for the brand
        
        Returns:
            Validated Brand instance
        """
        return cls(
            id=brand_id or 0,  # Will be set by database
            name=name,
            slug=slug,
            alternative_names=alternative_names or [],
            **kwargs
        )

    def to_db_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for database insertion."""
        data = self.model_dump()
        # Remove id if it's 0 (new record)
        if data.get('id') == 0:
            data.pop('id')
        return data


class Product(BaseDBModel):
    """
    Primary domain model for products.
    
    This model represents a product with normalized slug, readable name, alternative names,
    and brand reference. Follows the same pattern as Brand table.
    """

    id: int = Field(..., description="Auto-incrementing internal product ID", ge=0)
    slug: str = Field(..., description="Normalized product identifier", min_length=1, max_length=255)
    name: str = Field(..., description="Readable product name", min_length=1, max_length=255)
    alternative_names: list[str] = Field(default_factory=list, description="Alternative readable names for matching and deduplication")
    brand_id: int = Field(..., description="Foreign key reference to brand table", gt=0)

    @field_validator('alternative_names', mode='before')
    @classmethod
    def handle_none_alternative_names(cls, v):
        """Handle None values from database for alternative_names."""
        return v if v is not None else []

    @field_validator('slug')
    @classmethod
    def validate_slug(cls, v: str) -> str:
        """Validate slug is normalized format."""
        if not v.replace('-', '').replace('_', '').replace(' ', '').isalnum():
            raise ValueError("slug must contain only alphanumeric characters, hyphens, underscores, and spaces")
        return v.lower()

    @staticmethod
    def normalize_name(name: str, brand_name: str) -> str:
        """
        Normalize product name for smart matching while preserving case.
        
        Applies the following transformations:
        1. Strip and normalize whitespace
        2. Remove brand name from beginning if present (full match)
        3. Remove parenthetical comments: "Altra Lone Peak 9 (or Experience Wild 2)" -> "Altra Lone Peak 9"
        4. Remove gender specifics: "Men's", "Women's", "Woman's", etc.
        5. Remove everything after '/' (after removing parentheses)
        
        NOTE: This preserves the original case for display purposes.
        Use .lower() when comparing for matching.
        
        Args:
            name: Raw product name to normalize
            brand_name: Brand name to remove from beginning of product name
            
        Returns:
            Normalized name preserving original case
        """
        import re
        
        if not name:
            return ""
        
        # Step 1: Strip and normalize whitespace
        normalized = name.strip()
        
        # Step 2: Remove brand name from beginning if present (case insensitive full match)
        if brand_name and brand_name.strip():
            brand_pattern = re.escape(brand_name.strip())
            # Match brand name at the beginning, followed by space or end of string
            normalized = re.sub(rf'^{brand_pattern}\s+', '', normalized, flags=re.IGNORECASE)
        
        # Step 3: Remove parenthetical comments
        # Remove anything in parentheses including the parentheses
        normalized = re.sub(r'\s*\([^)]*\)', '', normalized)
        
        # Step 4: Remove gender specifics (case insensitive)
        # Remove "Men's", "Women's", "Woman's", "Mens", "Womens", etc.
        gender_patterns = [
            r'\b(?:men\'?s?|women\'?s?|woman\'?s?)\s+',  # At start of words
            r'\s+(?:men\'?s?|women\'?s?|woman\'?s?)\b',  # At end of words
        ]
        for pattern in gender_patterns:
            normalized = re.sub(pattern, ' ', normalized, flags=re.IGNORECASE)
        
        # Step 5: Remove everything after '/' 
        if '/' in normalized:
            normalized = normalized.split('/')[0]
        
        # Final cleanup - normalize whitespace but preserve case
        normalized = re.sub(r'\s+', ' ', normalized).strip()
        
        return normalized

    @staticmethod
    def generate_slug(name: str) -> str:
        """
        Generate a URL-friendly slug from a name.
        
        Args:
            name: Name to convert to slug (should be pre-normalized)
            
        Returns:
            Slug-friendly string (lowercase, hyphens instead of spaces)
        """
        import re
        
        if not name:
            return ""
        
        # Convert to lowercase and replace spaces with hyphens
        slug = name.lower().strip()
        slug = re.sub(r'[^\w\s-]', '', slug)  # Remove special chars except spaces and hyphens
        slug = re.sub(r'\s+', '-', slug)  # Replace spaces with hyphens
        slug = re.sub(r'-+', '-', slug)  # Collapse multiple hyphens
        slug = slug.strip('-')  # Remove leading/trailing hyphens
        
        return slug

    def matches_normalized_name(self, other_name: str, brand_name: str) -> bool:
        """
        Check if this product matches another name using normalized comparison.
        
        Args:
            other_name: Name to compare against
            brand_name: Brand name for normalization context
            
        Returns:
            True if the normalized names match (case-insensitive)
        """
        self_normalized = self.normalize_name(self.name, brand_name).lower()
        other_normalized = self.normalize_name(other_name, brand_name).lower()
        return self_normalized == other_normalized

    def matches_any_name(self, other_name: str, brand_name: str) -> bool:
        """
        Check if this product matches another name using any of its names (main name or alternatives).
        
        Args:
            other_name: Name to compare against
            brand_name: Brand name for normalization context
            
        Returns:
            True if any normalized name matches (case-insensitive)
        """
        other_normalized = self.normalize_name(other_name, brand_name).lower()
        
        # Check main name
        if self.normalize_name(self.name, brand_name).lower() == other_normalized:
            return True
        
        # Check alternative names
        for alt_name in self.alternative_names:
            if self.normalize_name(alt_name, brand_name).lower() == other_normalized:
                return True
        
        return False

    @classmethod
    def create_new(
        cls,
        name: str,
        brand: 'Brand',
        slug: str | None = None,
        alternative_names: list[str] | None = None,
        product_id: int | None = None,
        **kwargs
    ) -> 'Product':
        """
        Factory method to create a new Product with proper defaults.
        
        Args:
            name: Readable product name
            brand: Brand model instance containing ID and name
            slug: Optional normalized identifier, generated from name if not provided
            alternative_names: Optional list of alternative readable names
            product_id: Optional product ID (for existing products)
            **kwargs: Additional fields for the product
        
        Returns:
            Validated Product instance
        """
        # Normalize the name first and generate slug if not provided
        normalized_name = cls.normalize_name(name, brand.name)
        if slug is None:
            slug = cls.generate_slug(normalized_name)
        
        # Prepare alternative names list
        alt_names = list(alternative_names) if alternative_names else []
        
        # Add original name as alternative if it's different from normalized name
        if name.strip() != normalized_name and name.strip() not in alt_names:
            alt_names.append(name.strip())
        
        return cls(
            id=product_id or 0,  # Will be set by database
            slug=slug,
            name=normalized_name,  # Use normalized name for storage
            alternative_names=alt_names,
            brand_id=brand.id,
            **kwargs
        )

    def to_db_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for database insertion."""
        data = self.model_dump()
        # Remove id if it's 0 (new record)
        if data.get('id') == 0:
            data.pop('id')
        return data


class Prompt(BaseDBModel):
    """
    Primary domain model for generated prompts.
    
    This model represents a single consumer-friendly prompt generated from a product attribute.
    """

    prompt_id: UUID = uuid_field("Unique identifier for the prompt")
    attribute: str = Field(..., description="Product attribute this prompt is for", min_length=1, max_length=500)
    attribute_value: str | None = Field(None, description="Optional specific value for the attribute", max_length=255)
    prompt: str = Field(..., description="Generated consumer-friendly prompt", min_length=1)

    # Validators
    validate_prompt_id = uuid_validator('prompt_id')

    @classmethod
    def create_new(
        cls,
        attribute: str,
        prompt: str,
        attribute_value: str | None = None,
        prompt_id: UUID | str | None = None,
        **kwargs
    ) -> 'Prompt':
        """
        Factory method to create a new Prompt with proper defaults.
        
        Args:
            attribute: Product attribute this prompt is for
            prompt: Generated consumer-friendly prompt
            attribute_value: Optional specific value for the attribute
            prompt_id: Optional UUID string, generates new one if not provided
            **kwargs: Additional fields for the prompt
        
        Returns:
            Validated Prompt instance
        """
        return cls(
            prompt_id=prompt_id or uuid.uuid4(),
            attribute=attribute,
            attribute_value=attribute_value,
            prompt=prompt,
            **kwargs
        )

    def to_csv_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for CSV writing."""
        # Build CSV dict with specific fields (renamed from prompt_id to id for CSV)
        csv_data = {
            'id': self.prompt_id,
            'attribute': self.attribute,
            'attribute_value': self.attribute_value if self.attribute_value else '',
            'prompt': self.prompt
        }

        return csv_data
