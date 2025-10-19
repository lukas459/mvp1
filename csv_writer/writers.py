"""
CSV writer utilities that use the domain model.
"""

import csv
from pathlib import Path

from db.models import ACPQuery, Recommendation


class ACPQueryCSVWriter:
    """CSV writer for ACPQuery model following the original CSV format."""

    CSV_FIELDNAMES = [
        'query_id', 'timestamp', 'user_query',
        'openai_websearch_tool_user_location_city',
        'openai_websearch_tool_user_location_country',
        'openai_websearch_tool_user_location_region',
        'openai_websearch_tool_user_location_timezone',
        'openai_websearch_tool_search_context_size',
        'openai_created_at', 'openai_status', 'openai_error',
        'openai_incomplete_details', 'openai_instructions',
        'openai_model', 'openai_temperature'
    ]

    def __init__(self, csv_file_path: Path):
        """
        Initialize CSV writer.
        
        Args:
            csv_file_path: Path to the CSV file
        """
        self.csv_file_path = csv_file_path

    def ensure_headers(self) -> None:
        """Ensure CSV file exists with proper headers."""
        if not self.csv_file_path.exists():
            with open(self.csv_file_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
                writer.writeheader()

    def write_query(self, query: ACPQuery) -> None:
        """
        Write a single ACPQuery to CSV file.
        
        Args:
            query: The ACPQuery model instance to write
        """
        self.ensure_headers()

        with open(self.csv_file_path, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
            csv_data = query.to_csv_dict()
            # Ensure we only write fields that exist in the CSV format
            filtered_data = {k: csv_data.get(k, '') for k in self.CSV_FIELDNAMES}
            writer.writerow(filtered_data)

    def write_queries(self, queries: list[ACPQuery]) -> None:
        """
        Write multiple ACPQuery instances to CSV file.
        
        Args:
            queries: List of ACPQuery model instances to write
        """
        if not queries:
            return

        self.ensure_headers()

        with open(self.csv_file_path, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
            for query in queries:
                csv_data = query.to_csv_dict()
                filtered_data = {k: csv_data.get(k, '') for k in self.CSV_FIELDNAMES}
                writer.writerow(filtered_data)


class RecommendationCSVWriter:
    """CSV writer for Recommendation model following the original CSV format."""

    CSV_FIELDNAMES = [
        'recommendation_id', 'query_id', 'rank', 'product_model',
        'product_brand', 'product_link', 'reason'
    ]

    def __init__(self, csv_file_path: Path):
        """
        Initialize CSV writer.
        
        Args:
            csv_file_path: Path to the CSV file
        """
        self.csv_file_path = csv_file_path

    def ensure_headers(self) -> None:
        """Ensure CSV file exists with proper headers."""
        if not self.csv_file_path.exists():
            with open(self.csv_file_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
                writer.writeheader()

    def write_recommendation(self, recommendation: Recommendation) -> None:
        """
        Write a single Recommendation to CSV file.
        
        Args:
            recommendation: The Recommendation model instance to write
        """
        self.ensure_headers()

        with open(self.csv_file_path, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
            csv_data = recommendation.to_csv_dict()
            # Ensure we only write fields that exist in the CSV format
            filtered_data = {k: csv_data.get(k, '') for k in self.CSV_FIELDNAMES}
            writer.writerow(filtered_data)

    def write_recommendations(self, recommendations: list[Recommendation]) -> None:
        """
        Write multiple Recommendation instances to CSV file.
        
        Args:
            recommendations: List of Recommendation model instances to write
        """
        if not recommendations:
            return

        self.ensure_headers()

        with open(self.csv_file_path, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
            for recommendation in recommendations:
                csv_data = recommendation.to_csv_dict()
                filtered_data = {k: csv_data.get(k, '') for k in self.CSV_FIELDNAMES}
                writer.writerow(filtered_data)


class SourcesCSVWriter:
    """CSV writer for web search sources."""

    CSV_FIELDNAMES = ['query_id', 'source_position', 'website', 'path', 'url']

    def __init__(self, csv_file_path: Path):
        """Initialize CSV writer."""
        self.csv_file_path = csv_file_path

    def ensure_headers(self) -> None:
        """Ensure CSV file exists with proper headers."""
        if not self.csv_file_path.exists():
            with open(self.csv_file_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
                writer.writeheader()

    def write_sources(self, query_id: str, sources: list[str]) -> None:
        """Write sources to CSV file."""
        from urllib.parse import urlparse
        
        self.ensure_headers()
        
        with open(self.csv_file_path, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
            
            for position, url in enumerate(sources, 1):
                parsed_url = urlparse(url)
                website = f"{parsed_url.scheme}://{parsed_url.netloc}"
                
                row_data = {
                    'query_id': query_id,
                    'source_position': position,
                    'website': website,
                    'path': parsed_url.path,
                    'url': url
                }
                writer.writerow(row_data)


class AnnotationsCSVWriter:
    """CSV writer for URL annotations/citations."""

    CSV_FIELDNAMES = ['query_id', 'recommendation_rank', 'website', 'path', 'url', 'start_index', 'end_index']

    def __init__(self, csv_file_path: Path):
        """Initialize CSV writer."""
        self.csv_file_path = csv_file_path

    def ensure_headers(self) -> None:
        """Ensure CSV file exists with proper headers."""
        if not self.csv_file_path.exists():
            with open(self.csv_file_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
                writer.writeheader()

    def write_annotations(self, query_id: str, annotations: list) -> None:
        """Write annotations to CSV file."""
        from urllib.parse import urlparse
        
        self.ensure_headers()
        
        with open(self.csv_file_path, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
            
            for annotation in annotations:
                parsed_url = urlparse(annotation.url)
                website = f"{parsed_url.scheme}://{parsed_url.netloc}"
                
                row_data = {
                    'query_id': query_id,
                    'website': website,
                    'path': parsed_url.path,
                    'url': annotation.url,
                    'start_index': annotation.start_index,
                    'end_index': annotation.end_index,
                    'recommendation_rank': ','.join(map(str, annotation.recommendation_ranks)) if hasattr(annotation, 'recommendation_ranks') and annotation.recommendation_ranks else ''
                }
                writer.writerow(row_data)


class PromptsCSVWriter:
    """CSV writer for generated prompts."""

    CSV_FIELDNAMES = ['id', 'attribute', 'prompt']

    def __init__(self, csv_file_path: Path):
        """Initialize CSV writer."""
        self.csv_file_path = csv_file_path

    def ensure_headers(self) -> None:
        """Ensure CSV file exists with proper headers."""
        if not self.csv_file_path.exists():
            with open(self.csv_file_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
                writer.writeheader()

    def write_prompts(self, prompts: list) -> None:
        """Write prompts to CSV file using Prompt model's to_csv_dict method."""
        from db.models import Prompt
        
        self.ensure_headers()
        
        with open(self.csv_file_path, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.CSV_FIELDNAMES)
            for prompt in prompts:
                # Handle both Prompt domain model and legacy format
                if isinstance(prompt, Prompt):
                    row_data = prompt.to_csv_dict()
                else:
                    # Legacy support for PromptOutput objects
                    row_data = {
                        'id': prompt.id if hasattr(prompt, 'id') else prompt.prompt_id,
                        'attribute': prompt.attribute,
                        'prompt': prompt.prompt
                    }
                writer.writerow(row_data)
