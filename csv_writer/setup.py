"""
CSV file setup and initialization utilities.
"""

import csv
from pathlib import Path


def setup_csv_files(output_dir: Path) -> tuple[Path, Path, Path, Path]:
    """Setup and create CSV files with headers if they don't exist."""
    output_dir.mkdir(parents=True, exist_ok=True)
    
    queries_csv = output_dir / "queries.csv"
    sources_csv = output_dir / "sources.csv"
    recommendations_csv = output_dir / "recommendations.csv"
    annotations_csv = output_dir / "annotations.csv"
    
    # Ensure queries CSV exists (using ACPQueryCSVWriter headers)
    # This is handled by ACPQueryCSVWriter.ensure_headers()
    
    # Setup sources CSV
    if not sources_csv.exists():
        with open(sources_csv, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['query_id', 'source_position', 'website', 'path', 'url']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
    
    # Setup recommendations CSV (now handled by RecommendationCSVWriter)
    # The headers here are for backward compatibility with existing code
    if not recommendations_csv.exists():
        with open(recommendations_csv, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['query_id', 'rank', 'brand', 'model', 'url', 'reason']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
    
    # Setup annotations CSV
    if not annotations_csv.exists():
        with open(annotations_csv, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['query_id', 'recommendation_rank', 'website', 'path', 'url', 'start_index', 'end_index']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
    
    return queries_csv, sources_csv, recommendations_csv, annotations_csv


def setup_sources_csv(csv_file: Path) -> None:
    """Ensure sources CSV file exists with proper headers."""
    if not csv_file.exists():
        with open(csv_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['query_id', 'source_position', 'website', 'path', 'url']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()


def setup_annotations_csv(csv_file: Path) -> None:
    """Ensure annotations CSV file exists with proper headers."""
    if not csv_file.exists():
        with open(csv_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['query_id', 'recommendation_rank', 'website', 'path', 'url', 'start_index', 'end_index']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()