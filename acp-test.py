#!/usr/bin/env python3
"""
ACP Test - Hello World with pydantic-ai and OpenAI ChatGPT
"""

import os
from dotenv import load_dotenv
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel

# Load environment variables
load_dotenv()

def main():
    # Initialize OpenAI model
    model = OpenAIChatModel('gpt-3.5-turbo')
    
    # Create agent
    agent = Agent(
        model,
        system_prompt='You are a helpful assistant that responds concisely.',
    )
    
    # Simple hello world interaction
    result = agent.run_sync('Say hello world in a creative way!')
    
    print("🤖 AI Response:")
    print(result.output)

if __name__ == "__main__":
    main()