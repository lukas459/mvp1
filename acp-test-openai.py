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

from csv_writer import (ACPQueryCSVWriter, AnnotationsCSVWriter,
                        RecommendationCSVWriter, SourcesCSVWriter,
                        setup_csv_files)
from db.models import ACPQuery, Annotation, Recommendation, Source
from db.postgresql import (PostgreSQLAnnotationRepository,
                           PostgreSQLQueryRepository,
                           PostgreSQLRecommendationRepository,
                           PostgreSQLSourceRepository)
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
    recommendation_ranks: list[int] = []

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

def save_sources(user_query: UserQuery, sources: list[str], csv_file: Path):
    """Save web search sources to database and CSV file"""
    
    # Convert source URLs to Source domain models
    source_models = []
    for position, url in enumerate(sources, 1):
        source_model = Source.create_new(
            query_id=user_query.id,
            url=url,
            source_position=position
        )
        source_models.append(source_model)
    
    # Save to database
    db_repo = PostgreSQLSourceRepository()
    try:
        db_repo.save_sources(source_models)
    finally:
        db_repo.close()
    
    # Save to CSV using the CSV writer (which expects original string URLs)
    csv_writer = SourcesCSVWriter(csv_file)
    csv_writer.write_sources(user_query.id, sources)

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

def save_annotations(user_query: UserQuery, annotations: list[URLCitation], csv_file: Path):
    """Save URL annotations to database and CSV file"""
    
    # Convert URLCitation to Annotation domain models
    annotation_models = []
    for ann in annotations:
        annotation_model = Annotation.create_new(
            query_id=user_query.id,
            url=ann.url,
            start_index=ann.start_index,
            end_index=ann.end_index,
            title=ann.title,
            recommendation_ranks=ann.recommendation_ranks if hasattr(ann, 'recommendation_ranks') else []
        )
        annotation_models.append(annotation_model)
    
    # Save to database
    db_repo = PostgreSQLAnnotationRepository()
    try:
        db_repo.save_annotations(annotation_models)
    finally:
        db_repo.close()
    
    # Save to CSV using the CSV writer (which expects original URLCitation objects)
    csv_writer = AnnotationsCSVWriter(csv_file)
    csv_writer.write_annotations(user_query.id, annotations)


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

def read_prompts_from_csv(csv_file_path: str) -> list[str]:
    """Read prompts from CSV file and return list of prompt strings."""
    prompts = []
    csv_path = Path(csv_file_path)
    
    if not csv_path.exists():
        raise FileNotFoundError(f"Input file not found: {csv_file_path}")
    
    with open(csv_path, 'r', newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            if 'prompt' in row and row['prompt'].strip():
                prompts.append(row['prompt'].strip())
    
    return prompts

def process_single_query(product_category: str, query: str) -> None:
    """Process a single query and save results."""
    user_query = UserQuery.create(query)
    
    # Configure and run LLM calls
    response, web_search_tool_config = configure_and_run_llm(product_category, user_query)
    
    # Parse the response into their objects
    product_recommendations = response.output_parsed
    sources = extract_sources(response)
    annotations = extract_annotations(response, product_recommendations.recommendations)
    
    # Build the CSV paths
    output_dir = Path("./tmp/output")
    queries_csv, sources_csv, recommendations_csv, annotations_csv = setup_csv_files(output_dir)
    
    # Save to CSV and database
    save_query(user_query, web_search_tool_config, response, queries_csv)
    save_recommendations(user_query, product_recommendations.recommendations, recommendations_csv)
    save_sources(user_query, sources, sources_csv)
    save_annotations(user_query, annotations, annotations_csv)
    
    # Print results
    print_results(user_query, response, product_recommendations, sources, annotations)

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
        nargs="?",
        help="User query for the product recommendation (required if --input-file not provided)"
    )
    parser.add_argument(
        "--input-file",
        type=str,
        default="./tmp/output/prompts.csv",
        help="Path to CSV file containing prompts (default: ./tmp/output/prompts.csv)"
    )
    args = parser.parse_args()
    
    # Determine mode: single query or input file
    if args.query:
        # Single query mode - ignore input file
        input_file_path = None
    else:
        # Input file mode - use input file
        input_file_path = args.input_file
        if not Path(input_file_path).exists():
            parser.error(f"Input file not found: {input_file_path}")
    
    load_dotenv()
    
    if input_file_path:
        # Input file mode: process multiple prompts from CSV
        print(f"Reading prompts from: {input_file_path}")
        
        try:
            prompts = read_prompts_from_csv(input_file_path)
            print(f"Found {len(prompts)} prompts to process")
            
            for i, prompt in enumerate(prompts, 1):
                print(f"\n{'='*80}")
                print(f"Processing prompt {i}/{len(prompts)}: {prompt}")
                print(f"{'='*80}")
                
                try:
                    process_single_query(args.product_category, prompt)
                    print(f"✅ Successfully processed prompt {i}")
                except Exception as e:
                    print(f"❌ Error processing prompt {i}: {e}")
                    continue
                    
        except FileNotFoundError as e:
            print(f"Error: {e}")
            return
        except Exception as e:
            print(f"Error reading prompts: {e}")
            return
            
    else:
        # Single query mode: process single query
        print(f"Processing single query: {args.query}")
        try:
            process_single_query(args.product_category, args.query)
            print("✅ Successfully processed query")
        except Exception as e:
            print(f"❌ Error processing query: {e}")
            return

if __name__ == "__main__":
    main()
