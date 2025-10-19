#!/usr/bin/env python3
"""
ACP Test - Product Recommendation with OpenAI SDK
- Take product category and user query
- Use OpenAI API with web search to find the best recommendations
- Save the recommendations, sources and citations
- Extract web search sources from response.output web_search_call items
- Extract URL citations from response.output message content annotations
"""

import argparse
import csv
import os
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

import openai
from dotenv import load_dotenv
from pydantic import BaseModel

from db.csv_writer import ACPQueryCSVWriter, RecommendationCSVWriter
from db.models import ACPQuery, Recommendation
from db.postgresql import PostgreSQLQueryRepository, PostgreSQLRecommendationRepository
from prompts import SHOPPER_ASSISTANT_SYSTEM_PROMPT


class ProductRecommendation(BaseModel):
    rank: int
    product_model: str
    product_brand: str
    product_link: str
    reason: str

class ProductRecommendations(BaseModel):
    recommendations: list[ProductRecommendation]

class URLCitation(BaseModel):
    end_index: int
    start_index: int
    title: str
    url: str
    recommendation_ranks: list[int] = []  # List of ranks this annotation is associated with

class UserQuery(BaseModel):
    id: str
    timestamp: int
    query: str

    @classmethod
    def create(cls, query: str) -> 'UserQuery':
        """Create a new UserQuery instance with generated ID and current timestamp"""
        return cls(
            id=str(uuid.uuid4()),
            timestamp=int(time.time()),
            query=query
        )

def remove_query_params(url: str) -> str:
    """Remove query parameters from URL"""
    parsed_url = urlparse(url)
    return f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"

def get_recommendation_ranks_by_url_match(annotation_url: str, recommendations: list[ProductRecommendation]) -> list[int]:
    """
    Determine which recommendation ranks an annotation belongs to by matching URLs.
    Extracts URLs from the reason field (markdown format) and compares with annotation URL.
    Returns a list of all matching ranks.
    """
    import re

    clean_annotation_url = remove_query_params(annotation_url)
    matching_ranks = []

    for rec in recommendations:
        # Extract URLs from markdown format in reason field: [text](url)
        markdown_urls = re.findall(r'\[.*?\]\((https?://[^\)]+)\)', rec.reason)

        for url in markdown_urls:
            clean_rec_url = remove_query_params(url)
            if clean_annotation_url == clean_rec_url:
                matching_ranks.append(rec.rank)
                break  # No need to check other URLs in this recommendation

    return matching_ranks

def extract_sources(response) -> list[str]:
    sources = []

    for output_item in response.output:
        if output_item.type == "web_search_call" and output_item.action.type == "search":
            if output_item.action.sources:
                sources.extend(remove_query_params(source.url) for source in output_item.action.sources)

    return sources

def extract_annotations(response, recommendations: list[ProductRecommendation]) -> list[URLCitation]:
    annotations = []

    for output_item in response.output:
        if output_item.type == "message":
            for content in output_item.content:
                if content.type == "output_text":
                    for annotation in content.annotations:
                        if annotation.type == "url_citation":
                            recommendation_ranks = get_recommendation_ranks_by_url_match(
                                annotation.url, recommendations
                            )
                            annotations.append(URLCitation(
                                end_index=annotation.end_index,
                                start_index=annotation.start_index,
                                title=annotation.title,
                                url=remove_query_params(annotation.url),
                                recommendation_ranks=recommendation_ranks
                            ))

    return annotations

def save_query(user_query: UserQuery, web_search_tool_config: dict, response, csv_file: Path):
    """Create and save query to both CSV and database."""
    acp_query = ACPQuery.from_openai_response(
        user_query=user_query.query,
        web_search_config=web_search_tool_config,
        openai_response=response,
        query_id=user_query.id,
        timestamp=user_query.timestamp
    )

    # Save to CSV
    csv_writer = ACPQueryCSVWriter(csv_file)
    csv_writer.write_query(acp_query)

    # Save to DB
    try:
        db_repository = PostgreSQLQueryRepository()
        db_repository.save_query(acp_query)
        db_repository.close()
    except Exception:
        pass

def save_sources_to_csv(user_query: UserQuery, sources: list[str], csv_file: Path):
    """Save web search sources to CSV file"""

    # Write to CSV
    with open(csv_file, 'a', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['query_id', 'source_position', 'website', 'path', 'url']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        # Write each source
        for position, url in enumerate(sources):
            parsed_url = urlparse(url)

            # Keep everything before the path (scheme + netloc)
            website = f"{parsed_url.scheme}://{parsed_url.netloc}"

            row_data = {
                'query_id': user_query.id,
                'source_position': position,
                'website': website,
                'path': parsed_url.path,
                'url': url
            }

            writer.writerow(row_data)

def save_recommendations(user_query: UserQuery, recommendations: list[ProductRecommendation], csv_file: Path):
    """Save product recommendations to database and CSV file"""
    
    # Convert ProductRecommendation to Recommendation domain models
    recommendation_models = []
    for rec in recommendations:
        recommendation_model = Recommendation.create_new(
            query_id=user_query.id,
            rank=rec.rank,
            product_model=rec.product_model,
            product_brand=rec.product_brand,
            product_link=rec.product_link,
            reason=rec.reason
        )
        recommendation_models.append(recommendation_model)
    
    # Save to database
    db_repo = PostgreSQLRecommendationRepository()
    try:
        db_repo.save_recommendations(recommendation_models)
    finally:
        db_repo.close()
    
    # Save to CSV using the new CSV writer
    csv_writer = RecommendationCSVWriter(csv_file)
    csv_writer.write_recommendations(recommendation_models)

def save_annotations_to_csv(user_query: UserQuery, annotations: list[URLCitation], csv_file: Path):
    """Save URL annotations to CSV file"""

    # Write to CSV
    with open(csv_file, 'a', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['query_id', 'recommendation_rank', 'website', 'path', 'url', 'start_index', 'end_index']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        # Write each annotation
        for annotation in annotations:
            parsed_url = urlparse(annotation.url)

            # Keep everything before the path (scheme + netloc)
            website = f"{parsed_url.scheme}://{parsed_url.netloc}"

            row_data = {
                'query_id': user_query.id,
                'website': website,
                'path': parsed_url.path,
                'url': annotation.url,
                'start_index': annotation.start_index,
                'end_index': annotation.end_index,
                'recommendation_rank': ','.join(map(str, annotation.recommendation_ranks)) if annotation.recommendation_ranks else ''
            }

            writer.writerow(row_data)

def setup_csv_files(output_dir: Path) -> tuple[Path, Path, Path, Path]:
    """Setup and create CSV files with headers if they don't exist."""
    output_dir.mkdir(parents=True, exist_ok=True)
    
    queries_csv = output_dir / "queries.csv"
    sources_csv = output_dir / "sources.csv"
    recommendations_csv = output_dir / "recommendations.csv"
    annotations_csv = output_dir / "annotations.csv"
    
    if not sources_csv.exists():
        with open(sources_csv, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['query_id', 'source_position', 'website', 'path', 'url']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
    
    if not recommendations_csv.exists():
        with open(recommendations_csv, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['query_id', 'rank', 'brand', 'model', 'url', 'reason']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
    
    if not annotations_csv.exists():
        with open(annotations_csv, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['query_id', 'recommendation_rank', 'website', 'path', 'url', 'start_index', 'end_index']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
    
    return queries_csv, sources_csv, recommendations_csv, annotations_csv

def configure_and_run_llm(product_category: str, user_query: UserQuery) -> tuple:
    """Configure OpenAI client and run the LLM call."""
    client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
    
    # Web search tool configuration
    web_search_tool_config = {
        "type": "web_search",
        "search_context_size": "high",
        "user_location": {
            "type": "approximate",
            "city": "New York City",
            "country": "US",
            "region": "NY",
            "timezone": "America/New_York"
        }
    }
    
    response = client.responses.parse(
        model="gpt-4o",
        tools=[web_search_tool_config],
        input=[
            {
                "role": "system",
                "content": SHOPPER_ASSISTANT_SYSTEM_PROMPT.format(product_category=product_category)
            },
            {
                "role": "user",
                "content": user_query.query
            }
        ],
        text_format=ProductRecommendations,
        include=["web_search_call.action.sources"],
        store=False,  # do not store the state of the conversations in openai
        temperature=0.7,
        tool_choice="required"
    )
    
    return response, web_search_tool_config

def print_results(user_query: UserQuery, response, product_recommendations: ProductRecommendations, sources: list[str], annotations: list[URLCitation]):
    """Print all results to console."""
    print(f"Query ID: {user_query.id}")
    print(f"Query: {user_query.query}")
    
    print("="*70)
    print(f"Response ID: {response.id}")
    print(f"Status: {response.status}")
    print("="*70)
    
    # Print recommendations
    for rec in product_recommendations.recommendations:
        print(f"\n{rec.rank}. {rec.product_model}")
        print(f"   Brand: {rec.product_brand}")
        print(f"   Reason: {rec.reason}")
        print(f"   Link: {rec.product_link}")
    
    print("\n" + "="*70)
    print("📚 Web Search Sources")
    print("="*70)
    
    for i, url in enumerate(sources, 1):
        print(f"\n[{i}] {url}")
    
    print("\n" + "="*70)
    print("📖 Web Search Annotations")
    print("="*70)
    
    for i, annotation in enumerate(annotations, 1):
        print(f"\n[{i}] {annotation.title}")
        print(f"    URL: {annotation.url}")
        print(f"    Position: {annotation.start_index}-{annotation.end_index}")
        ranks_display = ','.join(map(str, annotation.recommendation_ranks)) if annotation.recommendation_ranks else 'Not associated'
        print(f"    Recommendation Ranks: {ranks_display}")

def main():
    """Main function following the specified order."""
    # Parse arguments
    parser = argparse.ArgumentParser(description="Generate product recommendations using OpenAI with web search")
    parser.add_argument(
        "product_category",
        help="Product category (e.g., 'running shoes', 'smartphones', 'laptops')"
    )
    parser.add_argument(
        "query",
        help="User query for the product recommendation"
    )
    args = parser.parse_args()
    
    load_dotenv()
    user_query = UserQuery.create(args.query)
    
    # Configure and run LLM calls
    response, web_search_tool_config = configure_and_run_llm(args.product_category, user_query)
    
    # Parse the response into their objects
    product_recommendations = response.output_parsed
    sources = extract_sources(response)
    annotations = extract_annotations(response, product_recommendations.recommendations)
    
    # Build the CSV paths
    output_dir = Path("./tmp/output")
    queries_csv, sources_csv, recommendations_csv, annotations_csv = setup_csv_files(output_dir)
    
    # Save to CSV
    save_query(user_query, web_search_tool_config, response, queries_csv)
    save_recommendations(user_query, product_recommendations.recommendations, recommendations_csv)
    save_sources_to_csv(user_query, sources, sources_csv)
    save_annotations_to_csv(user_query, annotations, annotations_csv)
    
    # Call the function to do the printing
    print_results(user_query, response, product_recommendations, sources, annotations)

if __name__ == "__main__":
    main()
