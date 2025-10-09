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
from typing import List
from dotenv import load_dotenv
from pydantic import BaseModel
import openai

class ShoeRecommendation(BaseModel):
    rank: int
    product_name: str
    brand: str
    reason: str
    product_link: str

class ShoeRecommendations(BaseModel):
    recommendations: List[ShoeRecommendation]

class URLCitation(BaseModel):
    end_index: int
    start_index: int
    title: str
    url: str

def extract_sources(response) -> List[str]:
    sources = []
    
    for output_item in response.output:
        if output_item.type == "web_search_call" and output_item.action.type == "search":
            if output_item.action.sources:
                sources.extend(source.url for source in output_item.action.sources)
                        
    return sources

def extract_annotations(response) -> List[URLCitation]:
    annotations = []
    
    for output_item in response.output:
        if output_item.type == "message":
            for content in output_item.content:
                if content.type == "output_text":
                    for annotation in content.annotations:
                        if annotation.type == "url_citation":
                            annotations.append(URLCitation(
                                end_index=annotation.end_index,
                                start_index=annotation.start_index,
                                title=annotation.title,
                                url=annotation.url
                            ))
    
    return annotations

def main():
    load_dotenv()
    
    # Get user query from command line argument
    if len(sys.argv) < 2:
        print("Usage: uv run acp-test-openai.py '<your query>'")
        print("Example: uv run acp-test-openai.py 'running shoes for knee problems'")
        sys.exit(1)
    
    user_query = sys.argv[1]
    print(f"Query: {user_query}")

    client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
    
    system_prompt = (
        "You are a helpful assistant that helps choose running shoes based on customer needs. "
        "Search the web for current running shoe information to find the best options that match the user's specific requirements. "
        "Focus on finding shoes that will help solve their particular running challenges and provide resolution. "
        "As you provide the reason, ensure to annotate the quotes and provide the citations. "
        "Look for recent models with good reviews. "
        "Provide exactly 5 ranked recommendations that best address the user's needs."
    )
    
    response = client.responses.parse(
        model="gpt-4o",
        tools=[
            {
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
        ],
        input=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_query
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
    shoe_recommendations = response.output_parsed
    
    for rec in shoe_recommendations.recommendations: # type: ignore
        print(f"\n{rec.rank}. {rec.product_name}")
        print(f"   Brand: {rec.brand}")
        print(f"   Reason: {rec.reason}")
        print(f"   Link: {rec.product_link}")
    
    print("\n" + "=" * 70)
    print("📚 Web Search Sources")
    print("=" * 70)
    
    sources = extract_sources(response)
    for i, url in enumerate(sources, 1):
        print(f"\n[{i}] {url}")

    print("\n" + "=" * 70)
    print("📖 Web Search Annotations")
    print("=" * 70)
    
    annotations = extract_annotations(response)
    for i, annotation in enumerate(annotations, 1):
        print(f"\n[{i}] {annotation.title}")
        print(f"    URL: {annotation.url}")
        print(f"    Position: {annotation.start_index}-{annotation.end_index}")

if __name__ == "__main__":
    main()