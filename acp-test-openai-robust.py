#!/usr/bin/env python3
"""
ACP Test - Running Shoes Recommendation with OpenAI SDK Direct (Robust JSON Parsing)
Using pydantic-ai internals and pydantic-core for robust JSON handling
"""

import os
import re
from typing import List, Any, Dict
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError
import openai
import json
import pydantic_core
from pydantic_ai._utils import strip_markdown_fences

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

class RobustJSONExtractor:
    """
    Robust JSON extractor using pydantic-ai's internal utilities
    and pydantic-core for handling malformed JSON responses
    """
    
    @staticmethod
    def strip_markdown_fences(text: str) -> str:
        """
        Enhanced version of pydantic-ai's strip_markdown_fences
        Handles multiple markdown formats and JSON schema mixing
        """
        if text.startswith('{'):
            return text
        
        # Try pydantic-ai's original function first
        stripped = strip_markdown_fences(text)
        if stripped != text:
            return stripped
        
        # Enhanced patterns for complex markdown structures
        patterns = [
            r'```json\s*(\{.*?\})\s*```',  # Standard markdown JSON blocks
            r'```\s*(\{.*?\})\s*```',      # Generic code blocks with JSON
            r'(?:Here.*?JSON.*?:?\s*)?(\{.*?\})',  # JSON after explanatory text
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return text
    
    @staticmethod
    def extract_recommendations_array(text: str) -> str:
        """
        Extract the recommendations array from malformed JSON that mixes
        schema definitions with actual data, with enhanced parsing
        """
        # Look for the recommendations array specifically - more robust pattern
        patterns = [
            r'"recommendations"\s*:\s*(\[.*?\])\s*(?:\}|$)',  # Array at end of object
            r'"recommendations"\s*:\s*(\[.*?\])',  # Basic array pattern
            r'(?:"recommendations":\s*)?(\[\s*\{[^}]*"rank"[^}]*\}.*?\])',  # Array with rank objects
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.DOTALL)
            if match:
                recommendations_array = match.group(1)
                # Clean up the array - ensure it's properly closed
                if not recommendations_array.rstrip().endswith(']'):
                    # Find the last complete object
                    last_brace = recommendations_array.rfind('}')
                    if last_brace != -1:
                        recommendations_array = recommendations_array[:last_brace + 1] + ']'
                
                return f'{{"recommendations": {recommendations_array}}}'
        
        return text
    
    @staticmethod
    def fix_incomplete_objects(json_str: str) -> str:
        """
        Fix incomplete JSON objects by adding missing required fields
        """
        try:
            # Parse to detect structure
            data = pydantic_core.from_json(json_str, allow_partial='trailing-strings')
            
            if isinstance(data, dict) and 'recommendations' in data:
                recommendations = data['recommendations']
                if isinstance(recommendations, list):
                    # Fix each recommendation object
                    for i, rec in enumerate(recommendations):
                        if isinstance(rec, dict):
                            # Ensure all required fields exist
                            if 'rank' not in rec:
                                rec['rank'] = i + 1
                            if 'product_name' not in rec:
                                rec['product_name'] = f"Unknown Product {i + 1}"
                            if 'brand' not in rec:
                                rec['brand'] = "Unknown Brand"
                            if 'reason' not in rec:
                                rec['reason'] = "No reason provided"
                            if 'product_link' not in rec:
                                rec['product_link'] = "No link available"
                
                return pydantic_core.to_json(data).decode()
            
        except Exception:
            pass
        
        return json_str
    
    @staticmethod
    def validate_and_parse_json(text: str, model_class: type[BaseModel]) -> BaseModel:
        """
        Use pydantic-core for robust JSON parsing with partial content support
        """
        # Step 1: Clean markdown fences
        cleaned_text = RobustJSONExtractor.strip_markdown_fences(text)
        
        # Step 2: Try extracting recommendations array first (most common issue)
        try:
            extracted_json = RobustJSONExtractor.extract_recommendations_array(cleaned_text)
            fixed_json = RobustJSONExtractor.fix_incomplete_objects(extracted_json)
            
            parsed_data = pydantic_core.from_json(
                fixed_json,
                allow_partial='trailing-strings'
            )
            return model_class.model_validate(parsed_data)
        except (pydantic_core.ValidationError, ValueError) as e:
            print(f"Enhanced array extraction failed: {e}")
            
            # Step 3: Try direct pydantic-core parsing with partial support
            try:
                # Use pydantic-core's robust JSON parser with trailing strings support
                parsed_data = pydantic_core.from_json(
                    cleaned_text, 
                    allow_partial='trailing-strings'
                )
                return model_class.model_validate(parsed_data)
            except (pydantic_core.ValidationError, ValueError) as e2:
                print(f"Direct parsing failed: {e2}")
                
                # Step 4: Manual JSON object extraction as last resort
                try:
                    # Find the first complete JSON object
                    start_idx = cleaned_text.find('{')
                    if start_idx == -1:
                        raise ValueError("No JSON object found")
                    
                    brace_count = 0
                    end_idx = -1
                    
                    for i in range(start_idx, len(cleaned_text)):
                        if cleaned_text[i] == '{':
                            brace_count += 1
                        elif cleaned_text[i] == '}':
                            brace_count -= 1
                            if brace_count == 0:
                                end_idx = i + 1
                                break
                    
                    if end_idx != -1:
                        json_str = cleaned_text[start_idx:end_idx]
                        fixed_json = RobustJSONExtractor.fix_incomplete_objects(json_str)
                        parsed_data = pydantic_core.from_json(fixed_json)
                        return model_class.model_validate(parsed_data)
                    
                except (pydantic_core.ValidationError, ValueError) as e3:
                    print(f"Manual extraction failed: {e3}")
                    raise ValueError(f"All JSON parsing methods failed. Original errors: {e}, {e2}, {e3}")

class OpenAIResponseProcessor:
    """
    Process OpenAI Responses API output using pydantic-ai-style content extraction
    """
    
    @staticmethod
    def extract_content_from_response(response) -> str | None:
        """
        Extract text content from OpenAI response using pydantic-ai's approach
        """
        if not hasattr(response, 'output') or not response.output:
            return None
        
        # Find the message output in the output list (similar to pydantic-ai's approach)
        for output_item in response.output:
            if hasattr(output_item, 'content') and output_item.content:
                for content_item in output_item.content:
                    if hasattr(content_item, 'text'):
                        return content_item.text
        
        return None
    
    @staticmethod
    def extract_annotations_from_response(response) -> List[SearchAnnotation]:
        """
        Extract web search annotations from OpenAI response
        """
        annotations = []
        found_annotations = []
        
        if hasattr(response, 'output') and response.output:
            for output_item in response.output:
                if hasattr(output_item, 'content') and output_item.content:
                    for content_item in output_item.content:
                        if hasattr(content_item, 'annotations') and content_item.annotations:
                            found_annotations.extend(content_item.annotations)
        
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
            except ValidationError as e:
                print(f"Error processing annotation {i}: {e}")
                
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
    
    # Create the response with web search tool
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
        store=True,
        temperature=0.7,
        tool_choice="auto"
    )
    
    print("🏃‍♂️ Running Shoes Recommendations for Knee Problems (Robust Parsing):")
    print("=" * 70)
    
    # Parse the response using robust processing
    print(f"Response ID: {response.id}")
    print(f"Status: {response.status}")
    
    # Extract and parse structured recommendations using robust methods
    try:
        # Extract content using pydantic-ai-style processor
        content = OpenAIResponseProcessor.extract_content_from_response(response)
        
        if content:
            print(f"✅ Extracted content length: {len(content)}")
            
            # Use robust JSON extraction and validation
            shoe_recommendations = RobustJSONExtractor.validate_and_parse_json(
                content, 
                ShoeRecommendations
            )
            
            print("✅ Successfully parsed structured recommendations")
            
            # Print structured results
            for rec in shoe_recommendations.recommendations:
                print(f"\n{rec.rank}. {rec.product_name}")
                print(f"   Brand: {rec.brand}")
                print(f"   Reason: {rec.reason}")
                print(f"   Link: {rec.product_link}")
        else:
            print("❌ No content found in response")
            
    except Exception as e:
        print(f"❌ Error parsing recommendations: {e}")
        print(f"Raw response type: {type(response)}")
    
    # Extract and display annotations using robust processor
    print("\n" + "=" * 70)
    print("📚 Web Search Sources and Citations (Robust Processing):")
    print("=" * 70)
    
    try:
        annotations = OpenAIResponseProcessor.extract_annotations_from_response(response)
        
        if annotations:
            print(f"✅ Found {len(annotations)} annotations")
            for i, annotation in enumerate(annotations, 1):
                print(f"\n[{i}] {annotation.title}")
                print(f"    URL: {annotation.url}")
                print(f"    Text: {annotation.text[:200]}{'...' if len(annotation.text) > 200 else ''}")
                print(f"    Position: {annotation.start_index}-{annotation.end_index}")
        else:
            print("❌ No annotations found in response")
            
    except Exception as e:
        print(f"❌ Error processing annotations: {e}")

if __name__ == "__main__":
    main()