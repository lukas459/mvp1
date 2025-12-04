#!/usr/bin/env python3
"""
Generate Consumer Prompts - Generate consumer-friendly prompts from product attribute CSV input
- Read CSV input from ./tmp/input/attributes.csv with fields: attribute, reasoning
- Use OpenAI GPT-4o (without web search) to generate consumer-friendly prompts for each product attribute
- Save to database only (CSV export available via make export-csv)
- Configurable number of prompts per attribute (default: 2)
"""

import argparse
import csv
import os
import sys
from pathlib import Path

import openai
from dotenv import load_dotenv
from pydantic import BaseModel

from logging_config import get_logger

from db.models import Prompt
from db.postgresql import PostgreSQLPromptRepository
from prompts import (
    PRODUCT_ATTRIBUTE_SYSTEM_PROMPT,
    PRODUCT_ATTRIBUTE_USER_PROMPT_TEMPLATE,
)

logger = get_logger(__name__)


class PromptGeneration(BaseModel):
    prompts: list[str]


class AttributeInput(BaseModel):
    attribute: str
    values: list[str] | None = None
    why: str
    possible_queries: str
    attribute_explanation: str


def read_attributes_csv(csv_file: Path) -> list[AttributeInput]:
    """Read attributes from CSV file"""
    attributes = []

    with open(csv_file, newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for row_num, row in enumerate(reader, 1):
            try:
                # Parse values field - could be newline or space separated
                values_raw = row.get('Values', row.get('values', '')).strip()
                values = None
                if values_raw:
                    # Split by newlines first, then by spaces if no newlines
                    if '\n' in values_raw:
                        values = [v.strip() for v in values_raw.split('\n') if v.strip()]
                    else:
                        values = [v.strip() for v in values_raw.split() if v.strip()]
                
                attributes.append(AttributeInput(
                    attribute=row.get('Attribute', row.get('attribute', '')),
                    values=values,
                    why=row.get('Why', row.get('why', '')),
                    possible_queries=row.get('Possible queries', row.get('possible_queries', '')),
                    attribute_explanation=row.get('Attribute Explanation', row.get('attribute_explanation', ''))
                ))
            except KeyError as e:
                logger.error("Missing column in CSV file", extra={
                    "file_path": str(csv_file),
                    "row_number": row_num,
                    "missing_column": str(e),
                    "available_columns": list(row.keys()),
                    "operation": "csv_parsing_error"
                })
                raise

    return attributes


def generate_prompts_for_attribute_value(
    client: openai.OpenAI, 
    attribute_input: AttributeInput, 
    value: str | None,
    product_category: str, 
    num_prompts: int = 2
) -> list[str]:
    """Generate consumer-friendly prompts for a given product attribute (and optionally value) using OpenAI GPT-4o"""

    system_prompt = PRODUCT_ATTRIBUTE_SYSTEM_PROMPT.format(
        product_category=product_category,
        num_prompts=num_prompts
    )

    # Add value line if value is provided
    value_line = f"Specific Value: {value}\n" if value else ""
    
    user_prompt = PRODUCT_ATTRIBUTE_USER_PROMPT_TEMPLATE.format(
        product_category=product_category,
        attribute=attribute_input.attribute,
        value_line=value_line,
        why=attribute_input.why,
        possible_queries=attribute_input.possible_queries,
        attribute_explanation=attribute_input.attribute_explanation
    )

    logger.info("Starting OpenAI API call for prompt generation", extra={
        "attribute": attribute_input.attribute,
        "value": value,
        "product_category": product_category,
        "num_prompts_requested": num_prompts,
        "model": "gpt-4o",
        "operation": "api_call_start"
    })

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

    logger.info("OpenAI API call completed for prompt generation", extra={
        "attribute": attribute_input.attribute,
        "value": value,
        "prompts_generated": len(response.output_parsed.prompts),
        "response_id": response.id,
        "operation": "api_call_complete"
    })

    return response.output_parsed.prompts


def save_prompts(prompts: list[Prompt]):
    """Save generated prompts to database"""

    # Save to database
    db_repo = PostgreSQLPromptRepository()
    try:
        db_repo.save_prompts(prompts)
        logger.debug("Prompts saved to database", extra={
            "prompts_count": len(prompts),
            "attributes": list(set(p.attribute for p in prompts)),
            "operation": "prompts_save"
        })
    finally:
        db_repo.close()


def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Generate consumer-friendly prompts from product attributes")
    parser.add_argument(
        "product_category",
        nargs='+',  # Accept multiple words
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
    args = parser.parse_args()
    
    # Join multi-word product categories
    product_category = ' '.join(args.product_category) if isinstance(args.product_category, list) else args.product_category

    load_dotenv()

    logger.info("Starting prompt generation process", extra={
        "product_category": product_category,
        "prompts_per_attribute": args.num_prompts,
        "attributes_file": args.attributes_file,
        "operation": "generation_start"
    })

    # Setup paths
    input_csv = Path(args.attributes_file)

    # Validate input file exists
    if not input_csv.exists():
        logger.error("Input file not found", extra={
            "file_path": str(input_csv),
            "expected_columns": ["Attribute", "Values", "Why", "Possible queries", "Attribute Explanation"],
            "operation": "file_validation"
        })
        logger.info("Example usage: uv run acp-generate-prompts.py 'running shoes' --attributes-file ./my-attributes.csv --num-prompts 3")
        sys.exit(1)

    # Initialize OpenAI client
    client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

    # Read attributes from input CSV
    logger.info("Reading attributes from CSV file", extra={
        "file_path": str(input_csv),
        "operation": "csv_read_start"
    })
    attributes = read_attributes_csv(input_csv)
    logger.info("Attributes loaded successfully", extra={
        "attributes_count": len(attributes),
        "attributes": [attr.attribute for attr in attributes],
        "operation": "csv_read_complete"
    })

    # Generate prompts for each attribute
    all_prompts = []

    for i, attr in enumerate(attributes, 1):
        # If attribute has values, generate prompts for each value
        if attr.values:
            logger.info("Processing attribute with values", extra={
                "attribute": attr.attribute,
                "position": i,
                "total": len(attributes),
                "values_count": len(attr.values),
                "values": attr.values,
                "operation": "attribute_processing"
            })
            
            # Generate prompts for each value
            for value in attr.values:
                logger.info("Processing value for attribute", extra={
                    "attribute": attr.attribute,
                    "value": value,
                    "operation": "value_processing"
                })
                
                try:
                    generated_prompts = generate_prompts_for_attribute_value(
                        client, attr, value, product_category, args.num_prompts
                    )

                    for prompt_text in generated_prompts:
                        prompt_model = Prompt.create_new(
                            attribute=attr.attribute,
                            attribute_value=value,
                            prompt=prompt_text
                        )
                        all_prompts.append(prompt_model)
                        logger.info("Prompt generated with value", extra={
                            "attribute": attr.attribute,
                            "value": value,
                            "prompt_preview": prompt_text[:100] + "..." if len(prompt_text) > 100 else prompt_text,
                            "prompt_length": len(prompt_text),
                            "operation": "prompt_generated"
                        })

                except Exception as e:
                    logger.warning("Failed to generate prompts for attribute value", extra={
                        "attribute": attr.attribute,
                        "value": value,
                        "error": str(e),
                        "operation": "prompt_generation_error"
                    })
                    continue
        else:
            # No values, generate prompts for just the attribute
            logger.info("Processing attribute without values", extra={
                "attribute": attr.attribute,
                "position": i,
                "total": len(attributes),
                "why_preview": attr.why[:100] + "..." if len(attr.why) > 100 else attr.why,
                "operation": "attribute_processing"
            })
            
            try:
                generated_prompts = generate_prompts_for_attribute_value(
                    client, attr, None, product_category, args.num_prompts
                )

                for prompt_text in generated_prompts:
                    prompt_model = Prompt.create_new(
                        attribute=attr.attribute,
                        attribute_value=None,
                        prompt=prompt_text
                    )
                    all_prompts.append(prompt_model)
                    logger.info("Prompt generated", extra={
                        "attribute": attr.attribute,
                        "prompt_preview": prompt_text[:100] + "..." if len(prompt_text) > 100 else prompt_text,
                        "prompt_length": len(prompt_text),
                        "operation": "prompt_generated"
                    })

            except Exception as e:
                logger.warning("Failed to generate prompts for attribute", extra={
                    "attribute": attr.attribute,
                    "error": str(e),
                    "operation": "prompt_generation_error"
                })
                continue

    # Save all prompts to database
    logger.info("Saving generated prompts to database", extra={
        "total_prompts": len(all_prompts),
        "attributes_processed": len(set(p.attribute for p in all_prompts)),
        "operation": "database_save"
    })
    save_prompts(all_prompts)
    
    logger.info("Prompt generation process completed successfully", extra={
        "total_prompts_generated": len(all_prompts),
        "product_category": product_category,
        "operation": "generation_complete"
    })


if __name__ == "__main__":
    main()
