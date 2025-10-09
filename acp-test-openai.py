#!/usr/bin/env python3
"""
ACP Test - Running Shoes Recommendation with OpenAI SDK
- Take user query: "running shoes for knee problems"
- Use OpenAI API with web search to find the best recommendations
- Save the recommendations, sources and citations
- Extract web search sources from response.output web_search_call items
- Extract URL citations from response.output message content annotations
"""

import os
import sys
import csv
import uuid
import time
from pathlib import Path
from typing import List
from urllib.parse import urlparse
from dotenv import load_dotenv
from pydantic import BaseModel
import openai

class ShoeRecommendation(BaseModel):
    rank: int
    product_model: str
    product_brand: str
    product_link: str
    reason: str

class ShoeRecommendations(BaseModel):
    recommendations: List[ShoeRecommendation]

class URLCitation(BaseModel):
    end_index: int
    start_index: int
    title: str
    url: str
    recommendation_ranks: List[int] = []  # List of ranks this annotation is associated with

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

def get_recommendation_ranks_by_url_match(annotation_url: str, recommendations: List[ShoeRecommendation]) -> List[int]:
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

def extract_sources(response) -> List[str]:
    sources = []
    
    for output_item in response.output:
        if output_item.type == "web_search_call" and output_item.action.type == "search":
            if output_item.action.sources:
                sources.extend(remove_query_params(source.url) for source in output_item.action.sources)
                        
    return sources

def extract_annotations(response, recommendations: List[ShoeRecommendation]) -> List[URLCitation]:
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

def save_query_to_csv(user_query: UserQuery, web_search_tool_config: dict, response, csv_file: Path):
    """Save query data and OpenAI response info to CSV file"""
    
    # Extract user_location and search_context_size from tool config
    user_location = web_search_tool_config.get('user_location', {})
    search_context_size = web_search_tool_config.get('search_context_size', '')
    
    # Prepare row data
    row_data = {
        'query_id': user_query.id,
        'timestamp': user_query.timestamp,
        'user_query': user_query.query,
        'openai_websearch_tool_user_location_city': user_location.get('city', ''),
        'openai_websearch_tool_user_location_country': user_location.get('country', ''),
        'openai_websearch_tool_user_location_region': user_location.get('region', ''),
        'openai_websearch_tool_user_location_timezone': user_location.get('timezone', ''),
        'openai_websearch_tool_search_context_size': search_context_size,
        'openai_created_at': getattr(response, 'created_at', ''),
        'openai_status': getattr(response, 'status', ''),
        'openai_error': str(getattr(response, 'error', '')) if getattr(response, 'error', None) else '',
        'openai_incomplete_details': str(getattr(response, 'incomplete_details', '')) if getattr(response, 'incomplete_details', None) else '',
        'openai_instructions': str(getattr(response, 'instructions', '')) if getattr(response, 'instructions', None) else '',
        'openai_model': getattr(response, 'model', ''),
        'openai_temperature': getattr(response, 'temperature', '')
    }
    
    # Write to CSV
    with open(csv_file, 'a', newline='', encoding='utf-8') as csvfile:
        fieldnames = list(row_data.keys())
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writerow(row_data)

def save_sources_to_csv(user_query: UserQuery, sources: List[str], csv_file: Path):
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

def save_recommendations_to_csv(user_query: UserQuery, recommendations: List[ShoeRecommendation], csv_file: Path):
    """Save shoe recommendations to CSV file"""
    
    # Write to CSV
    with open(csv_file, 'a', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['query_id', 'rank', 'brand', 'model', 'url', 'reason']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        # Write each recommendation
        for rec in recommendations:
            row_data = {
                'query_id': user_query.id,
                'rank': rec.rank,
                'brand': rec.product_brand,
                'model': rec.product_model,
                'url': rec.product_link,
                'reason': rec.reason
            }
            
            writer.writerow(row_data)

def save_annotations_to_csv(user_query: UserQuery, annotations: List[URLCitation], csv_file: Path):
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

def main():
    load_dotenv()
    
    # Get user query from command line argument
    if len(sys.argv) < 2:
        print("Usage: uv run acp-test-openai.py '<your query>'")
        print("Example: uv run acp-test-openai.py 'running shoes for knee problems'")
        sys.exit(1)
    
    user_query = UserQuery.create(sys.argv[1])
    
    print(f"Query ID: {user_query.id}")
    print(f"Query: {user_query.query}")
    
    # Setup CSV files
    output_dir = Path("./tmp/output")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    queries_csv = output_dir / "queries.csv"
    sources_csv = output_dir / "sources.csv"
    recommendations_csv = output_dir / "recommendations.csv"
    annotations_csv = output_dir / "annotations.csv"
    
    # Create CSV files with headers if they don't exist
    if not queries_csv.exists():
        with open(queries_csv, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = [
                'query_id', 'timestamp', 'user_query',
                'openai_websearch_tool_user_location_city', 'openai_websearch_tool_user_location_country',
                'openai_websearch_tool_user_location_region', 'openai_websearch_tool_user_location_timezone',
                'openai_websearch_tool_search_context_size', 'openai_created_at', 'openai_status',
                'openai_error', 'openai_incomplete_details', 'openai_instructions', 'openai_model', 'openai_temperature'
            ]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
    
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

    client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
    
    system_prompt = (
        "You are a helpful assistant that helps choose running shoes based on customer needs. "
        "Search the web for current running shoe information to find the best options that match the user's specific requirements. "
        "Focus on finding shoes that will help solve their particular running challenges and provide resolution. "
        "As you provide the reason, ensure to annotate the quotes and provide the citations. "
        "Look for recent models with good reviews. "
        "Provide exactly 5 ranked recommendations that best address the user's needs."
    )
    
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
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_query.query
            }
        ],
        text_format=ShoeRecommendations,
        include=["web_search_call.action.sources"],
        store=False, # do not store the state of the conversations in openai
        temperature=0.7,
        tool_choice="required"
    )
    
    print("=" * 70)
    print(f"Response ID: {response.id}")
    print(f"Status: {response.status}")
    print("=" * 70)
    
    save_query_to_csv(user_query, web_search_tool_config, response, queries_csv)
    
    shoe_recommendations = response.output_parsed
    
    # Save recommendations to CSV
    save_recommendations_to_csv(user_query, shoe_recommendations.recommendations, recommendations_csv)
    
    for rec in shoe_recommendations.recommendations: # type: ignore
        print(f"\n{rec.rank}. {rec.product_model}")
        print(f"   Brand: {rec.product_brand}")
        print(f"   Reason: {rec.reason}")
        print(f"   Link: {rec.product_link}")
    
    print("\n" + "=" * 70)
    print("📚 Web Search Sources")
    print("=" * 70)
    
    sources = extract_sources(response)
    for i, url in enumerate(sources, 1):
        print(f"\n[{i}] {url}")
    
    save_sources_to_csv(user_query, sources, sources_csv)

    print("\n" + "=" * 70)
    print("📖 Web Search Annotations")
    print("=" * 70)
    
    annotations = extract_annotations(response, shoe_recommendations.recommendations)
    save_annotations_to_csv(user_query, annotations, annotations_csv)
    
    for i, annotation in enumerate(annotations, 1):
        print(f"\n[{i}] {annotation.title}")
        print(f"    URL: {annotation.url}")
        print(f"    Position: {annotation.start_index}-{annotation.end_index}")
        ranks_display = ','.join(map(str, annotation.recommendation_ranks)) if annotation.recommendation_ranks else 'Not associated'
        print(f"    Recommendation Ranks: {ranks_display}")

if __name__ == "__main__":
    main()