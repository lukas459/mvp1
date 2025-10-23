"""
Database models and schemas.
"""

import time
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ACPQuery(BaseModel):
    """
    Primary domain model for ACP queries.
    This is the first-class citizen - all operations flow through this model.
    """

    model_config = ConfigDict(
        validate_assignment=True,
        use_enum_values=True,
        extra="forbid",
        str_strip_whitespace=True
    )

    # Core required fields
    query_id: UUID = Field(..., description="Unique identifier for the query")
    timestamp: int = Field(..., description="Unix timestamp when query was created", gt=0)
    prompt_id: UUID = Field(..., description="Foreign key reference to prompts table")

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

    # Audit fields
    created_at: datetime = Field(default_factory=datetime.now, description="Record creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.now, description="Record last update timestamp")

    @field_validator('query_id')
    @classmethod
    def validate_query_id(cls, v: UUID | str) -> UUID:
        """Validate query_id is a valid UUID format."""
        if isinstance(v, UUID):
            return v
        try:
            return UUID(v)
        except ValueError:
            raise ValueError("query_id must be a valid UUID")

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

    @model_validator(mode='after')
    def validate_timestamps(self) -> 'ACPQuery':
        """Validate timestamp relationships."""
        now = datetime.now()

        # Ensure created_at is not in the future
        if self.created_at > now:
            raise ValueError("created_at cannot be in the future")

        # Ensure updated_at >= created_at
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be before created_at")

        return self

    @field_validator('prompt_id')
    @classmethod
    def validate_prompt_id(cls, v: UUID | str) -> UUID:
        """Validate prompt_id is a valid UUID format."""
        if isinstance(v, UUID):
            return v
        try:
            return UUID(v)
        except ValueError:
            raise ValueError("prompt_id must be a valid UUID")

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

    def update_status(self, status: str, error: str | None = None) -> 'ACPQuery':
        """Update the query status and return a new instance."""
        updates = {
            'openai_status': status,
            'updated_at': datetime.now()
        }
        if error is not None:
            updates['openai_error'] = error

        return self.model_copy(update=updates)


class Recommendation(BaseModel):
    """
    Primary domain model for product recommendations.
    This is the main entity for recommendation operations.
    """

    model_config = ConfigDict(
        validate_assignment=True,
        use_enum_values=True,
        extra="forbid",
        str_strip_whitespace=True
    )

    # Core required fields
    recommendation_id: UUID = Field(..., description="Unique identifier for the recommendation")
    query_id: UUID = Field(..., description="Foreign key to the query that generated this recommendation")
    rank: int = Field(..., description="Rank/position of this recommendation (1-based)", ge=1, le=100)
    product_model: str = Field(..., description="Product model name", min_length=1, max_length=500)
    product_brand_id: int = Field(..., description="Foreign key to the brand table", gt=0)
    product_link: str = Field(..., description="Link to the product", min_length=1)
    reason: str = Field(..., description="Reason for the recommendation", min_length=1)

    # Audit fields
    created_at: datetime = Field(default_factory=datetime.now, description="Record creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.now, description="Record last update timestamp")

    @field_validator('recommendation_id')
    @classmethod
    def validate_recommendation_id(cls, v: UUID | str) -> UUID:
        """Validate recommendation_id is a valid UUID format."""
        if isinstance(v, UUID):
            return v
        try:
            return UUID(v)
        except ValueError:
            raise ValueError("recommendation_id must be a valid UUID")

    @field_validator('query_id')
    @classmethod
    def validate_query_id(cls, v: UUID | str) -> UUID:
        """Validate query_id is a valid UUID format."""
        if isinstance(v, UUID):
            return v
        try:
            return UUID(v)
        except ValueError:
            raise ValueError("query_id must be a valid UUID")

    @field_validator('product_link')
    @classmethod
    def validate_product_link(cls, v: str) -> str:
        """Validate product_link is a valid URL format."""
        if not v.startswith(('http://', 'https://')):
            raise ValueError("product_link must be a valid URL starting with http:// or https://")
        return v

    @model_validator(mode='after')
    def validate_timestamps(self) -> 'Recommendation':
        """Validate timestamp relationships."""
        now = datetime.now()

        # Ensure created_at is not in the future
        if self.created_at > now:
            raise ValueError("created_at cannot be in the future")

        # Ensure updated_at >= created_at
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be before created_at")

        return self

    @classmethod
    def create_new(
        cls,
        query_id: UUID | str,
        rank: int,
        product_model: str,
        product_brand_id: int,
        product_link: str,
        reason: str,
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
            product_link=product_link,
            reason=reason,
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
                # Skip datetime fields for CSV (not in original CSV structure)
                continue

        # Remove audit fields that weren't in original CSV
        data.pop('created_at', None)
        data.pop('updated_at', None)

        return data


class Annotation(BaseModel):
    """
    Primary domain model for URL annotations/citations.
    Represents web search citations found in the response.
    """

    model_config = ConfigDict(
        validate_assignment=True,
        use_enum_values=True,
        extra="forbid",
        str_strip_whitespace=True
    )

    # Core required fields
    annotation_id: UUID = Field(..., description="Unique identifier for the annotation")
    query_id: UUID = Field(..., description="Foreign key to the query that generated this annotation")
    title: str | None = Field(None, description="Title of the cited content", max_length=500)
    url: str = Field(..., description="URL of the citation", min_length=1)
    start_index: int = Field(..., description="Start position in the text", ge=0)
    end_index: int = Field(..., description="End position in the text", gt=0)
    recommendation_ranks: list[int] = Field(default_factory=list, description="List of recommendation ranks this annotation is associated with")

    # Audit fields
    created_at: datetime = Field(default_factory=datetime.now, description="Record creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.now, description="Record last update timestamp")

    @field_validator('annotation_id')
    @classmethod
    def validate_annotation_id(cls, v: UUID | str) -> UUID:
        """Validate annotation_id is a valid UUID format."""
        if isinstance(v, UUID):
            return v
        try:
            return UUID(v)
        except ValueError:
            raise ValueError("annotation_id must be a valid UUID")

    @field_validator('query_id')
    @classmethod
    def validate_query_id(cls, v: UUID | str) -> UUID:
        """Validate query_id is a valid UUID format."""
        if isinstance(v, UUID):
            return v
        try:
            return UUID(v)
        except ValueError:
            raise ValueError("query_id must be a valid UUID")

    @field_validator('url')
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Validate url is a valid URL format."""
        if not v.startswith(('http://', 'https://')):
            raise ValueError("url must be a valid URL starting with http:// or https://")
        return v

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
        """Validate index relationships and timestamps."""
        # Ensure end_index > start_index
        if self.end_index <= self.start_index:
            raise ValueError("end_index must be greater than start_index")

        now = datetime.now()

        # Ensure created_at is not in the future
        if self.created_at > now:
            raise ValueError("created_at cannot be in the future")

        # Ensure updated_at >= created_at
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be before created_at")

        return self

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


class Source(BaseModel):
    """
    Primary domain model for web search sources.
    Represents URLs discovered during web search operations.
    """

    model_config = ConfigDict(
        validate_assignment=True,
        use_enum_values=True,
        extra="forbid",
        str_strip_whitespace=True
    )

    # Core required fields
    source_id: UUID = Field(..., description="Unique identifier for the source")
    query_id: UUID = Field(..., description="Foreign key to the query that generated this source")
    source_position: int = Field(..., description="Position/order of this source in results", ge=1)
    url: str = Field(..., description="URL of the source", min_length=1)

    # Audit fields
    created_at: datetime = Field(default_factory=datetime.now, description="Record creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.now, description="Record last update timestamp")

    @field_validator('source_id')
    @classmethod
    def validate_source_id(cls, v: UUID | str) -> UUID:
        """Validate source_id is a valid UUID format."""
        if isinstance(v, UUID):
            return v
        try:
            return UUID(v)
        except ValueError:
            raise ValueError("source_id must be a valid UUID")

    @field_validator('query_id')
    @classmethod
    def validate_query_id(cls, v: UUID | str) -> UUID:
        """Validate query_id is a valid UUID format."""
        if isinstance(v, UUID):
            return v
        try:
            return UUID(v)
        except ValueError:
            raise ValueError("query_id must be a valid UUID")

    @field_validator('url')
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Validate url is a valid URL format."""
        if not v.startswith(('http://', 'https://')):
            raise ValueError("url must be a valid URL starting with http:// or https://")
        return v

    @model_validator(mode='after')
    def validate_timestamps(self) -> 'Source':
        """Validate timestamp relationships."""
        now = datetime.now()

        # Ensure created_at is not in the future
        if self.created_at > now:
            raise ValueError("created_at cannot be in the future")

        # Ensure updated_at >= created_at
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be before created_at")

        return self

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

    def to_db_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for database insertion."""
        return self.model_dump()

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


class Brand(BaseModel):
    """
    Primary domain model for product brands.
    
    This model represents a brand with normalized naming and alternative names for deduplication.
    """

    model_config = ConfigDict(
        validate_assignment=True,
        use_enum_values=True,
        extra="forbid",
        str_strip_whitespace=True
    )

    id: int = Field(..., description="Auto-incrementing internal brand ID", gt=0)
    slug: str = Field(..., description="URL-friendly brand identifier", min_length=1, max_length=255)
    name: str = Field(..., description="Friendly brand name", min_length=1, max_length=255)
    alternative_names: list[str] = Field(default_factory=list, description="Alternative names for matching and deduplication")
    created_at: datetime = Field(default_factory=datetime.now, description="When the brand was created")
    updated_at: datetime = Field(default_factory=datetime.now, description="When the brand was last updated")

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


class Prompt(BaseModel):
    """
    Primary domain model for generated prompts.
    
    This model represents a single consumer-friendly prompt generated from a product attribute.
    """

    prompt_id: UUID = Field(..., description="Unique identifier for the prompt")
    attribute: str = Field(..., description="Product attribute this prompt is for", min_length=1, max_length=500)
    prompt: str = Field(..., description="Generated consumer-friendly prompt", min_length=1)
    created_at: datetime = Field(default_factory=datetime.now, description="When the prompt was created")
    updated_at: datetime = Field(default_factory=datetime.now, description="When the prompt was last updated")

    # UUID field automatically validates UUID format

    @classmethod
    def create_new(
        cls,
        attribute: str,
        prompt: str,
        prompt_id: UUID | str | None = None,
        **kwargs
    ) -> 'Prompt':
        """
        Factory method to create a new Prompt with proper defaults.
        
        Args:
            attribute: Product attribute this prompt is for
            prompt: Generated consumer-friendly prompt
            prompt_id: Optional UUID string, generates new one if not provided
            **kwargs: Additional fields for the prompt
        
        Returns:
            Validated Prompt instance
        """
        return cls(
            prompt_id=prompt_id or uuid.uuid4(),
            attribute=attribute,
            prompt=prompt,
            **kwargs
        )

    def to_db_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for database insertion."""
        return self.model_dump()

    def to_csv_dict(self) -> dict[str, Any]:
        """Convert to dictionary suitable for CSV writing."""
        # Build CSV dict with specific fields (renamed from prompt_id to id for CSV)
        csv_data = {
            'id': self.prompt_id,
            'attribute': self.attribute,
            'prompt': self.prompt
        }

        return csv_data
