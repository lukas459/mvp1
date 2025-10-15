"""
CSV writer utilities that use the domain model.
"""

import csv
from pathlib import Path
from typing import List
from .models import ACPQuery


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
    
    def write_queries(self, queries: List[ACPQuery]) -> None:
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