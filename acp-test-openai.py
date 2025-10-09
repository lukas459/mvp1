#!/usr/bin/env python3
"""
ACP Test - Running Shoes Recommendation with OpenAI SDK Direct (with web search)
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
    
    # Create the response with web search tool - back to working parameters
    response = client.responses.create(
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
        instructions=f"{system_prompt}\n\nCRITICAL: You MUST cite every claim with inline citations from your web search. Reference specific websites and articles. Include URLs in your reasoning for each recommendation.",
        input=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text", 
                        "text": f"{user_query} - I need current 2025 information with sources and citations.\n\nProvide exactly this JSON format with detailed citations:\n{json.dumps(ShoeRecommendations.model_json_schema(), indent=2)}"
                    }
                ]
            }
        ],
        # Clean parameters that work
        store=True,
        temperature=0.7,
        tool_choice="auto"
    )
    
    print("🏃‍♂️ Running Shoes Recommendations for Knee Problems:")
    print("=" * 60)
    
    # Parse the response
    print(f"Response ID: {response.id}")
    print(f"Status: {response.status}")
    
    # Extract and parse structured recommendations
    try:
        # Get the content from the response
        content = None
        if hasattr(response, 'choices') and response.choices:
            content = response.choices[0].message.content
        elif hasattr(response, 'content'):
            content = response.content
        elif hasattr(response, 'output'):
            # Find the message output in the output list
            for output_item in response.output:
                if hasattr(output_item, 'content') and output_item.content:
                    for content_item in output_item.content:
                        if hasattr(content_item, 'text'):
                            content = content_item.text
                            break
                    if content:
                        break
        
        # Try to parse JSON from content
        if content:
            # First try to find the recommendations array directly in malformed JSON
            recommendations_start = content.find('"recommendations": [')
            if recommendations_start != -1:
                # Extract just the recommendations array
                array_start = content.find('[', recommendations_start)
                if array_start != -1:
                    # Count brackets to find the end of the array
                    bracket_count = 0
                    array_end = -1
                    for i in range(array_start, len(content)):
                        if content[i] == '[':
                            bracket_count += 1
                        elif content[i] == ']':
                            bracket_count -= 1
                            if bracket_count == 0:
                                array_end = i + 1
                                break
                    
                    if array_end != -1:
                        recommendations_array = content[array_start:array_end]
                        # Create proper JSON structure
                        content_clean = f'{{"recommendations": {recommendations_array}}}'
                    else:
                        content_clean = content.strip()
                else:
                    content_clean = content.strip()
            else:
                # Find the JSON containing the recommendations
                json_start = content.find('{\n  \"recommendations\":')
                if json_start == -1:
                    # Try alternative format
                    json_start = content.find('{\"recommendations\":')
                
                if json_start != -1:
                    # Extract JSON from the found position
                    json_part = content[json_start:]
                    # Find the closing brace by counting braces
                    brace_count = 0
                    json_end = -1
                    for i, char in enumerate(json_part):
                        if char == '{':
                            brace_count += 1
                        elif char == '}':
                            brace_count -= 1
                            if brace_count == 0:
                                json_end = i + 1
                                break
                    
                    if json_end != -1:
                        content_clean = json_part[:json_end].strip()
                    else:
                        content_clean = json_part.strip()
                else:
                    # Fallback to original logic
                    content_clean = content.strip()
                    if content_clean.startswith('```json'):
                        content_clean = content_clean[7:]
                    if content_clean.endswith('```'):
                        content_clean = content_clean[:-3]
                    content_clean = content_clean.strip()
            
            # Parse JSON
            recommendations_data = json.loads(content_clean)
            shoe_recommendations = ShoeRecommendations(**recommendations_data)
            
            # Print structured results
            for rec in shoe_recommendations.recommendations:
                print(f"\n{rec.rank}. {rec.product_name}")
                print(f"   Brand: {rec.brand}")
                print(f"   Reason: {rec.reason}")
                print(f"   Link: {rec.product_link}")
        else:
            print("\nNo structured content found in response")
            
    except Exception as e:
        print(f"\nError parsing recommendations: {e}")
        # Fallback to raw response
        print(f"Raw response: {response}")
    
    # Extract and display annotations (web search sources)
    print("\n" + "=" * 60)
    print("📚 Web Search Sources and Citations:")
    print("=" * 60)
    
    annotations = []
    # Extract annotations from the output content
    found_annotations = []
    if hasattr(response, 'output') and response.output:
        for output_item in response.output:
            if hasattr(output_item, 'content') and output_item.content:
                for content_item in output_item.content:
                    if hasattr(content_item, 'annotations') and content_item.annotations:
                        found_annotations.extend(content_item.annotations)
    
    if found_annotations:
        for i, annotation in enumerate(found_annotations, 1):
            try:
                search_annotation = SearchAnnotation(
                    title=getattr(annotation, 'title', f'Source {i}'),
                    url=getattr(annotation, 'url', 'No URL'),
                    text=getattr(annotation, 'text', 'No text available'),
                    start_index=getattr(annotation, 'start_index', 0),
                    end_index=getattr(annotation, 'end_index', 0)
                )
                annotations.append(search_annotation)
                
                print(f"\n[{i}] {search_annotation.title}")
                print(f"    URL: {search_annotation.url}")
                print(f"    Text: {search_annotation.text[:200]}{'...' if len(search_annotation.text) > 200 else ''}")
                print(f"    Position: {search_annotation.start_index}-{search_annotation.end_index}")
                
            except Exception as e:
                print(f"\n[{i}] Error processing annotation: {e}")
                print(f"    Raw annotation: {annotation}")
    else:
        print("\nNo annotations found in response")
        # Try to find citations in other response attributes
        for attr in dir(response):
            if 'citation' in attr.lower() or 'source' in attr.lower() or 'annotation' in attr.lower():
                value = getattr(response, attr)
                if value:
                    print(f"Found {attr}: {value}")

if __name__ == "__main__":
    main()