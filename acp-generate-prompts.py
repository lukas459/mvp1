#!/usr/bin/env python3
"""
Generate Consumer Prompts - Generate consumer-friendly prompts from product attribute CSV input
- Read CSV input from ./tmp/input/attributes.csv with fields: attribute, reasoning
- Use OpenAI GPT-4o (without web search) to generate consumer-friendly prompts for each product attribute
- Output CSV to ./tmp/output/prompts.csv with fields: id, attribute, prompt
- Configurable number of prompts per attribute (default: 2)
"""

import argparse
import csv
import os
import sys
import uuid
from pathlib import Path

import openai
from dotenv import load_dotenv
from pydantic import BaseModel

from prompts import (
    PRODUCT_ATTRIBUTE_SYSTEM_PROMPT,
    PRODUCT_ATTRIBUTE_USER_PROMPT_TEMPLATE,
)


class PromptGeneration(BaseModel):
    prompts: list[str]


class AttributeInput(BaseModel):
    attribute: str
    reasoning: str


class PromptOutput(BaseModel):
    id: str
    attribute: str
    prompt: str

    @classmethod
    def create(cls, attribute: str, prompt: str) -> 'PromptOutput':
        """Create a new PromptOutput instance with generated ID"""
        return cls(
            id=str(uuid.uuid4()),
            attribute=attribute,
            prompt=prompt
        )


def read_attributes_csv(csv_file: Path) -> list[AttributeInput]:
    """Read attributes from CSV file"""
    attributes = []

    with open(csv_file, newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            attributes.append(AttributeInput(
                attribute=row['attribute'],
                reasoning=row['reasoning']
            ))

    return attributes


def generate_prompts_for_attribute(client: openai.OpenAI, attribute_input: AttributeInput, product_category: str, num_prompts: int = 2) -> list[str]:
    """Generate consumer-friendly prompts for a given product attribute using OpenAI GPT-4o"""

    system_prompt = PRODUCT_ATTRIBUTE_SYSTEM_PROMPT.format(
        product_category=product_category,
        num_prompts=num_prompts
    )

    user_prompt = PRODUCT_ATTRIBUTE_USER_PROMPT_TEMPLATE.format(
        product_category=product_category,
        attribute=attribute_input.attribute,
        reasoning=attribute_input.reasoning
    )

    response = client.responses.parse(
        model="gpt-4o",
        input=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        text_format=PromptGeneration,
        store=False,
        temperature=0.7
    )

    return response.output_parsed.prompts


def save_prompts_to_csv(prompts: list[PromptOutput], csv_file: Path):
    """Save generated prompts to CSV file"""

    # Create CSV with headers if it doesn't exist
    if not csv_file.exists():
        with open(csv_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['id', 'attribute', 'prompt']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()

    # Append prompts to CSV
    with open(csv_file, 'a', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['id', 'attribute', 'prompt']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        for prompt_output in prompts:
            row_data = {
                'id': prompt_output.id,
                'attribute': prompt_output.attribute,
                'prompt': prompt_output.prompt
            }
            writer.writerow(row_data)


def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Generate consumer-friendly prompts from product attributes")
    parser.add_argument(
        "product_category",
        help="Product category (e.g., 'running shoes', 'smartphones', 'laptops')"
    )
    parser.add_argument(
        "--num-prompts",
        type=int,
        default=2,
        help="Number of prompts to generate per attribute (default: 2)"
    )
    parser.add_argument(
        "--attributes-file",
        type=str,
        default="./tmp/input/attributes.csv",
        help="Path to the attributes CSV file (default: ./tmp/input/attributes.csv)"
    )
    parser.add_argument(
        "--output-file",
        type=str,
        default="./tmp/output/prompts.csv",
        help="Path to the output prompts CSV file (default: ./tmp/output/prompts.csv)"
    )
    args = parser.parse_args()

    load_dotenv()

    print(f"Starting prompt generation for '{args.product_category}' (generating {args.num_prompts} prompts per attribute)...")

    # Setup paths
    input_csv = Path(args.attributes_file)
    output_csv = Path(args.output_file)

    # Validate input file exists
    if not input_csv.exists():
        print(f"Error: Input file {input_csv} does not exist")
        print("Please create the input file with columns: attribute, reasoning")
        print(f"Example usage: uv run acp-generate-prompts.py 'running shoes' --attributes-file ./my-attributes.csv --output-file ./my-prompts.csv --num-prompts 3")
        sys.exit(1)

    # Create output directory
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    # Initialize OpenAI client
    client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

    # Read attributes from input CSV
    print(f"Reading attributes from {input_csv}")
    attributes = read_attributes_csv(input_csv)
    print(f"Found {len(attributes)} attributes to process")

    # Generate prompts for each attribute
    all_prompts = []

    for i, attr in enumerate(attributes, 1):
        print(f"\nProcessing attribute {i}/{len(attributes)}: {attr.attribute}")

        try:
            generated_prompts = generate_prompts_for_attribute(client, attr, args.product_category, args.num_prompts)

            for prompt_text in generated_prompts:
                prompt_output = PromptOutput.create(attr.attribute, prompt_text)
                all_prompts.append(prompt_output)
                print(f"  Generated prompt: {prompt_text[:100]}")

        except Exception as e:
            print(f"  Error generating prompts for '{attr.attribute}': {e}")
            continue

    # Save all prompts to output CSV
    print(f"\nSaving {len(all_prompts)} prompts to {output_csv}")
    save_prompts_to_csv(all_prompts, output_csv)

    print("\nPrompt generation completed successfully!")
    print(f"Output saved to: {output_csv}")


if __name__ == "__main__":
    main()
