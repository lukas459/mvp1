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
        temperature=0.3,
        tool_choice="auto"
    )
    
    print("🏃‍♂️ Running Shoes Recommendations for Knee Problems:")
    print("=" * 60)
    
    # Parse the response
    print(f"Response ID: {response.id}")
    print(f"Status: {response.status}")
    
    # Check for web search usage in the response
    if hasattr(response, 'reasoning') and response.reasoning:
        print(f"Reasoning: {response.reasoning}")
    
    # Extract the structured output
    output_data = None
    web_search_queries = []
    citations = []
    
    for output in response.output:
        if output.type == "web_search_call":
            web_search_queries.append(output.action.query)
        elif output.type == "message" and output.content:
            for content in output.content:
                if content.type == "output_text":
                    try:
                        # Parse the JSON from the text
                        json_text = content.text
                        json_data = json.loads(json_text)
                        recommendations = ShoeRecommendations(**json_data)
                        output_data = recommendations
                        
                        # Extract citations
                        if hasattr(content, 'annotations'):
                            citations = content.annotations
                            
                    except Exception as e:
                        print(f"Error parsing JSON output: {e}")
                        print(f"Raw text: {content.text[:500]}...")
    
    if output_data:
        # Print structured results
        for rec in output_data.recommendations:
            print(f"\n{rec.rank}. {rec.product_name}")
            print(f"   Brand: {rec.brand}")
            print(f"   Reason: {rec.reason}")
            print(f"   Link: {rec.product_link}")
    else:
        print("Could not parse structured output")
        print("Raw response:")
        for output in response.output:
            print(f"  Type: {output.type}")
            if hasattr(output, 'action'):
                print(f"  Action: {output.action}")
    
    # Print web search information
    if web_search_queries:
        print(f"\n🔍 Web Search Queries Used:")
        for i, query in enumerate(web_search_queries, 1):
            print(f"  {i}. {query}")
    
    # Print citations (multiple extraction methods)
    if citations:
        print(f"\n📚 Sources and Citations:")
        for i, citation in enumerate(citations, 1):
            if hasattr(citation, 'title'):
                print(f"  {i}. {citation.title}")
            if hasattr(citation, 'url'):
                print(f"     URL: {citation.url}")
            if hasattr(citation, 'start_index') and hasattr(citation, 'end_index'):
                print(f"     Referenced text position: {citation.start_index}-{citation.end_index}")
            print()
    else:
        print(f"\n⚠️  No citations found in annotations")
        
        # Alternative method: Extract citations from web search action
        print(f"\n🔍 Alternative Citation Extraction:")
        for output in response.output:
            if output.type == "web_search_call":
                print(f"   Web search performed: {output.action.query}")
                if hasattr(output.action, 'sources') and output.action.sources:
                    print(f"   Sources: {output.action.sources}")
                if hasattr(output, 'results'):
                    print(f"   Results: {output.results}")
        
        # Check if there are any URL patterns in the output text
        import re
        url_pattern = r'https?://[^\s\)]+(?:\?[^\s\)]*)?'
        for output in response.output:
            if output.type == "message" and output.content:
                for content in output.content:
                    if content.type == "output_text":
                        urls = re.findall(url_pattern, content.text)
                        if urls:
                            print(f"\n📎 URLs found in response text:")
                            for i, url in enumerate(urls, 1):
                                print(f"   {i}. {url}")
        
        # Check raw response for citation data
        response_dict = response.model_dump() if hasattr(response, 'model_dump') else response.__dict__
        for key, value in response_dict.items():
            if 'citation' in key.lower() or 'source' in key.lower() or 'reference' in key.lower():
                print(f"   Found {key}: {value}")
    
    print("\n" + "=" * 60)
    print("🔍 Web Search Metadata:")
    print("=" * 60)
    
    # Print detailed response information
    print(f"Model: {response.model}")
    print(f"Created at: {response.created_at}")
    print(f"Usage: {response.usage}")
    
    # Check for any web search related metadata
    response_dict = response.model_dump() if hasattr(response, 'model_dump') else response.__dict__
    
    # Look for web search indicators
    for key, value in response_dict.items():
        if any(term in str(key).lower() for term in ['search', 'source', 'citation', 'web', 'tool']):
            print(f"{key}: {value}")
    
    # Print full response for debugging
    print(f"\nFull response structure: {type(response)}")
    print(f"Response attributes: {[attr for attr in dir(response) if not attr.startswith('_')]}")
    
    # Print raw response data
    print(f"\nRaw response data:")
    try:
        print(json.dumps(response_dict, indent=2, default=str))
    except Exception as e:
        print(f"Could not serialize response: {e}")
        print(f"Response: {response}")
    
    print("\n" + "=" * 60)
    print("✅ Direct OpenAI SDK test completed!")

if __name__ == "__main__":
    main()