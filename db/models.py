"""
Database models and schemas.
"""

import uuid
import time
from datetime import datetime
from typing import Optional, Any, Dict
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator
from decimal import Decimal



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
    query_id: str = Field(..., description="Unique identifier for the query")
    timestamp: int = Field(..., description="Unix timestamp when query was created", gt=0)
    user_query: str = Field(..., description="The user's original query", min_length=1, max_length=2000)
    
    # Location and context fields
    openai_websearch_tool_user_location_city: Optional[str] = Field(None, max_length=255)
    openai_websearch_tool_user_location_country: Optional[str] = Field(None, max_length=10)
    openai_websearch_tool_user_location_region: Optional[str] = Field(None, max_length=10)
    openai_websearch_tool_user_location_timezone: Optional[str] = Field(None, max_length=255)
    openai_websearch_tool_search_context_size: Optional[str] = Field(None, max_length=50)
    
    # OpenAI response fields
    openai_created_at: Optional[Decimal] = Field(None, description="OpenAI API response created timestamp", ge=0)
    openai_status: Optional[str] = Field(None, max_length=50, description="Status of the OpenAI request")
    openai_error: Optional[str] = Field(None, description="Error message if any")
    openai_incomplete_details: Optional[str] = Field(None, description="Details about incomplete response")
    openai_instructions: Optional[str] = Field(None, description="Instructions sent to OpenAI")
    openai_model: Optional[str] = Field(None, max_length=100, description="OpenAI model used")
    openai_temperature: Optional[Decimal] = Field(None, description="Temperature parameter used", ge=0, le=2)
    
    # Audit fields
    created_at: datetime = Field(default_factory=datetime.now, description="Record creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.now, description="Record last update timestamp")
    
    @field_validator('query_id')
    @classmethod
    def validate_query_id(cls, v: str) -> str:
        """Validate query_id is a valid UUID format."""
        try:
            uuid.UUID(v)
            return v
        except ValueError:
            raise ValueError("query_id must be a valid UUID")
    
    @field_validator('openai_status')
    @classmethod
    def validate_openai_status(cls, v: Optional[str]) -> Optional[str]:
        """Validate openai_status is a known status."""
        if v is None:
            return v
        
        valid_statuses = {'completed', 'failed', 'in_progress', 'pending', 'cancelled'}
        if v.lower() not in valid_statuses:
            raise ValueError(f"openai_status must be one of: {valid_statuses}")
        return v.lower()
    
    @field_validator('openai_websearch_tool_user_location_country')
    @classmethod
    def validate_country_code(cls, v: Optional[str]) -> Optional[str]:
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
    
    @classmethod
    def create_new(
        cls,
        user_query: str,
        query_id: Optional[str] = None,
        timestamp: Optional[int] = None,
        **kwargs
    ) -> 'ACPQuery':
        """
        Factory method to create a new ACPQuery with proper defaults.
        
        Args:
            user_query: The user's search query
            query_id: Optional UUID string, generates new one if not provided
            timestamp: Optional unix timestamp, uses current time if not provided
            **kwargs: Additional fields for the query
        
        Returns:
            Validated ACPQuery instance
        """
        return cls(
            query_id=query_id or str(uuid.uuid4()),
            timestamp=timestamp or int(time.time()),
            user_query=user_query,
            **kwargs
        )
    
    @classmethod
    def from_openai_response(
        cls,
        user_query: str,
        web_search_config: Dict[str, Any],
        openai_response: Any,
        query_id: Optional[str] = None,
        timestamp: Optional[int] = None
    ) -> 'ACPQuery':
        """
        Factory method to create ACPQuery from OpenAI response and config.
        
        Args:
            user_query: The user's search query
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
        def safe_decimal(value) -> Optional[Decimal]:
            if value is None or value == '':
                return None
            try:
                return Decimal(str(value))
            except (ValueError, TypeError):
                return None
        
        def safe_str(value) -> Optional[str]:
            if value is None or value == '':
                return None
            return str(value)
        
        return cls(
            query_id=query_id or str(uuid.uuid4()),
            timestamp=timestamp or int(time.time()),
            user_query=user_query,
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
    
    def to_db_dict(self) -> Dict[str, Any]:
        """Convert to dictionary suitable for database insertion."""
        return self.model_dump()
    
    def to_csv_dict(self) -> Dict[str, Any]:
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
    
    def update_status(self, status: str, error: Optional[str] = None) -> 'ACPQuery':
        """Update the query status and return a new instance."""
        updates = {
            'openai_status': status,
            'updated_at': datetime.now()
        }
        if error is not None:
            updates['openai_error'] = error
        
        return self.model_copy(update=updates)