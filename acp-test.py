#!/usr/bin/env python3
"""
ACP Test - Running Shoes Recommendation Agent with pydantic-ai and OpenAI ChatGPT
"""

from typing import List
from dotenv import load_dotenv
from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIResponsesModel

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
    # Use OpenAI Responses API with web search capabilities
    model = OpenAIResponsesModel('gpt-4o')
    
    agent = Agent(
        model,
        output_type=ShoeRecommendations,
        tools=[],
        system_prompt=(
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
        ),
        
    )
    
    user_query = "running shoes for knee problems"
    result = agent.run_sync(user_query)
    
    print("🏃‍♂️ Running Shoes Recommendations for Knee Problems:")
    print("=" * 60)
    
    # Print structured results
    for rec in result.output.recommendations:
        print(f"\n{rec.rank}. {rec.product_name}")
        print(f"   Brand: {rec.brand}")
        print(f"   Reason: {rec.reason}")
        print(f"   Link: {rec.product_link}")
    
    print("\n" + "=" * 60)
    
if __name__ == "__main__":
    main()