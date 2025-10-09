#!/usr/bin/env python3
"""
ACP Test - Running Shoes Recommendation with OpenAI SDK Direct (Robust JSON Parsing)
Using pydantic-ai internals and pydantic-core for robust JSON handling
"""

import os
from typing import List
from dotenv import load_dotenv
from pydantic import BaseModel
import openai
import json

load_dotenv()

class ShoeRecommendation(BaseModel):
    rank: int
    product_name: str
    brand: str
    reason: str
    product_link: str

class ShoeRecommendations(BaseModel):
    recommendations: List[ShoeRecommendation]

class SearchAnnotation(BaseModel):
    title: str
    url: str
    text: str
    start_index: int
    end_index: int

def extract_annotations_from_response(response) -> List[SearchAnnotation]:
    """
    Extract web search annotations and sources from OpenAI response
    """
    annotations = []
    found_annotations = []
    
    if hasattr(response, 'output') and response.output:
        for output_item in response.output:
            # Extract from web_search_call.action.sources
            if hasattr(output_item, 'action') and hasattr(output_item.action, 'sources'):
                print(f"📋 Found web search sources: {len(output_item.action.sources)}")
                for i, source in enumerate(output_item.action.sources, 1):
                    try:
                        search_annotation = SearchAnnotation(
                            title=getattr(source, 'title', f'Web Search Source {i}'),
                            url=getattr(source, 'url', 'No URL'),
                            text=getattr(source, 'snippet', getattr(source, 'text', 'No text available')),
                            start_index=0,  # Web search sources don't have position data
                            end_index=0
                        )
                        annotations.append(search_annotation)
                    except Exception as e:
                        print(f"Error processing web search source {i}: {e}")
            
            # Extract from content annotations (citations)
            if hasattr(output_item, 'content') and output_item.content:
                for content_item in output_item.content:
                    if hasattr(content_item, 'annotations') and content_item.annotations:
                        print(f"📋 Found content annotations: {len(content_item.annotations)}")
                        found_annotations.extend(content_item.annotations)
    
    # Process content annotations
    for i, annotation in enumerate(found_annotations, len(annotations) + 1):
        try:
            search_annotation = SearchAnnotation(
                title=getattr(annotation, 'title', f'Citation {i}'),
                url=getattr(annotation, 'url', 'No URL'),
                text=getattr(annotation, 'text', 'No text available'),
                start_index=getattr(annotation, 'start_index', 0),
                end_index=getattr(annotation, 'end_index', 0)
            )
            annotations.append(search_annotation)
        except Exception as e:
            print(f"Error processing content annotation {i}: {e}")
            
    return annotations

def main():
    # Initialize OpenAI client
    client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
    
    # System prompt
    system_prompt = (
        "You are a helpful assistant that helps choose running shoes based on customer needs. "
        "IMPORTANT: You MUST search the web for current information. Your training data is outdated. "
        "Search the internet right now for the latest 2025 running shoe releases, current pricing, "
        "and recent customer reviews specifically for running shoes that help with knee problems. "
        "Look for shoes released in 2024-2025. Find current product pages and real-time availability. "
        "Do NOT use any information from your training data - only use fresh web search results. "
        "Search for terms like 'best running shoes 2025 knee problems', 'latest running shoes knee support', "
        "'running shoes knee pain 2025 reviews'. "
        "All your recommendations must be ranked and based on current web search results. "
        "Provide exactly 5 recommendations with the most recent models and current information."
    )
    
    user_query = "running shoes for knee problems"
    
    # Create the response with web search tool and structured output using responses.parse()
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
                "content": f"{system_prompt}\n\nCRITICAL: You MUST cite every claim with inline citations from your web search. Reference specific websites and articles. Include URLs in your reasoning for each recommendation."
            },
            {
                "role": "user",
                "content": f"{user_query} - I need current 2025 information with sources and citations."
            }
        ],
        # USE NATIVE STRUCTURED OUTPUT with text_format
        text_format=ShoeRecommendations,
        include=["web_search_call.action.sources"],
        store=True,
        temperature=0.7,
        tool_choice="auto"
    )
    
    print("🏃‍♂️ Running Shoes Recommendations for Knee Problems (Robust Parsing):")
    print("=" * 70)
    
    # Parse the response using robust processing
    print(f"Response ID: {response.id}")
    print(f"Status: {response.status}")
    
    # Extract structured recommendations from native OpenAI structured output
    try:
        # With responses.parse(), we get the parsed object directly
        shoe_recommendations = response.output_parsed
        
        print("✅ Successfully extracted structured recommendations")
        
        # Print structured results
        for rec in shoe_recommendations.recommendations:
            print(f"\n{rec.rank}. {rec.product_name}")
            print(f"   Brand: {rec.brand}")
            print(f"   Reason: {rec.reason}")
            print(f"   Link: {rec.product_link}")
        
    except Exception as e:
        print(f"❌ Error parsing recommendations: {e}")
        print(f"Raw response type: {type(response)}")
        print(f"Response attributes: {dir(response)}")
    
    # Extract and display annotations using robust processor
    print("\n" + "=" * 70)
    print("📚 Web Search Sources and Citations (Robust Processing):")
    print("=" * 70)
    
    annotations = extract_annotations_from_response(response)
    
    if annotations:
        print(f"✅ Found {len(annotations)} annotations")
        for i, annotation in enumerate(annotations, 1):
            print(f"\n[{i}] {annotation.title}")
            print(f"    URL: {annotation.url}")
            print(f"    Text: {annotation.text[:200]}{'...' if len(annotation.text) > 200 else ''}")
    else:
        print("❌ No annotations found in response")


if __name__ == "__main__":
    main()