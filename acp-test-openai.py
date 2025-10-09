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
    client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
    
    system_prompt = (
        "You are a helpful assistant that helps choose running shoes based on customer needs. "
        "Search the web for current running shoe information to find the best options that match the user's specific requirements. "
        "Focus on finding shoes that will help solve their particular running challenges and provide resolution. "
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
                "content": "running shoes for knee problems - I need current information to help me find the right running shoes."
            }
        ],
        text_format=ShoeRecommendations,
        include=["web_search_call.action.sources"],
        store=True,
        temperature=0.7,
        tool_choice="auto"
    )
    
    print("=" * 70)
    print(f"Response ID: {response.id}")
    print(f"Status: {response.status}")
    print("=" * 70)
    shoe_recommendations = response.output_parsed
    
    # Print structured results
    for rec in shoe_recommendations.recommendations:
        print(f"\n{rec.rank}. {rec.product_name}")
        print(f"   Brand: {rec.brand}")
        print(f"   Reason: {rec.reason}")
        print(f"   Link: {rec.product_link}")
        
    
    # Extract and display annotations using robust processor
    print("\n" + "=" * 70)
    print("📚 Web Search Sources and Citations:")
    print("=" * 70)
    
    annotations = extract_annotations_from_response(response)

    for i, annotation in enumerate(annotations, 1):
        print(f"\n[{i}] {annotation.title}")
        print(f"    URL: {annotation.url}")
        print(f"    Text: {annotation.text[:200]}{'...' if len(annotation.text) > 200 else ''}")


if __name__ == "__main__":
    main()