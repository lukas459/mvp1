#!/usr/bin/env python3
"""
YGP Generate Prompts - Generate consumer-friendly prompts from product attribute CSV input
- Read CSV input with fields: Attribute, Values (newline-separated)
- Use OpenAI GPT-4o (without web search) to generate consumer-friendly prompts for each product attribute
- Save to database only (CSV export available via make export-csv)
- Configurable number of prompts per attribute (default: 2)
"""

import argparse
import csv
import itertools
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
    YGP_PRODUCT_ATTRIBUTE_SYSTEM_PROMPT,
    YGP_PRODUCT_ATTRIBUTE_USER_PROMPT_TEMPLATE,
)

logger = get_logger(__name__)


class PromptGeneration(BaseModel):
    prompts: list[str]


class AttributeInput(BaseModel):
    attribute: str
    values: list[str] | None = None


def read_attributes_csv(csv_file: Path) -> list[AttributeInput]:
    """Read attributes from CSV file (Attribute and Values columns only)"""
    attributes = []

    with open(csv_file, newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for row_num, row in enumerate(reader, 1):
            try:
                # Parse values field - newline separated only
                # Support both 'Values' and 'Value' column names
                values_raw = row.get('Values', row.get('values', row.get('Value', row.get('value', '')))).strip()
                values = None
                if values_raw:
                    values = [v.strip() for v in values_raw.split('\n') if v.strip()]

                attributes.append(AttributeInput(
                    attribute=row.get('Attribute', row.get('attribute', '')),
                    values=values,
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


def generate_prompts_for_value(
    client: openai.OpenAI,
    product: str,
    product_category: str,
    num_prompts: int = 2,
    attr_value: str | None = None
) -> list[str]:
    """Generate consumer-friendly prompts for a given product value using OpenAI GPT-4o"""

    system_prompt = YGP_PRODUCT_ATTRIBUTE_SYSTEM_PROMPT.format(
        product_category=product_category,
        num_prompts=num_prompts
    )

    # Add attribute line if attr_value is provided
    attribute_line = f"Attribute value (MUST appear in prompt): {attr_value}\n" if attr_value else ""

    user_prompt = YGP_PRODUCT_ATTRIBUTE_USER_PROMPT_TEMPLATE.format(
        product_category=product_category,
        product=product,
        attribute_line=attribute_line,
    )

    logger.info("Starting OpenAI API call for prompt generation", extra={
        "product": product,
        "attr_value": attr_value,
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
        "product": product,
        "attr_value": attr_value,
        "prompts_generated": len(response.output_parsed.prompts),
        "response_id": response.id,
        "operation": "api_call_complete"
    })

    return response.output_parsed.prompts


def save_prompt(prompt: Prompt, db_repo: PostgreSQLPromptRepository):
    """Save a single generated prompt to database"""
    db_repo.save_prompts([prompt])
    logger.debug("Prompt saved to database", extra={
        "attribute": prompt.attribute,
        "attribute_value": prompt.attribute_value,
        "operation": "prompt_save"
    })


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
    parser.add_argument(
        "--interpolation-depth",
        type=int,
        default=2,
        help="Depth of attribute combinations (1=Product+single attr, 2=Product+2 attrs, etc. default: 1)"
    )
    args = parser.parse_args()
    
    # Join multi-word product categories
    product_category = ' '.join(args.product_category) if isinstance(args.product_category, list) else args.product_category

    load_dotenv()

    logger.info("Starting prompt generation process", extra={
        "product_category": product_category,
        "prompts_per_attribute": args.num_prompts,
        "attributes_file": args.attributes_file,
        "interpolation_depth": args.interpolation_depth,
        "operation": "generation_start"
    })

    # Setup paths
    input_csv = Path(args.attributes_file)

    # Validate input file exists
    if not input_csv.exists():
        logger.error("Input file not found", extra={
            "file_path": str(input_csv),
            "expected_columns": ["Attribute", "Values"],
            "operation": "file_validation"
        })
        logger.info("Example usage: uv run ygp-generate-prompts.py 'replacement parts' --attributes-file ./my-attributes.csv --num-prompts 3")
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

    # Generate prompts for each value within each attribute
    # First attribute (Products) generates prompts for its values alone
    # Subsequent attributes interpolate with Products values based on interpolation_depth
    all_prompts = []

    # Find the Products attribute (first attribute or one named "Products")
    products_attr = None
    other_attributes = []
    for attr in attributes:
        if attr.attribute.lower() == "products" or products_attr is None:
            if products_attr is None:
                products_attr = attr
            else:
                other_attributes.append(attr)
        else:
            other_attributes.append(attr)

    if not products_attr or not products_attr.values:
        logger.error("No Products attribute found or it has no values", extra={
            "operation": "missing_products"
        })
        sys.exit(1)

    # Filter out attributes without values
    valid_other_attributes = [attr for attr in other_attributes if attr.values]

    # Initialize database repository once for all saves
    db_repo = PostgreSQLPromptRepository()

    try:
        # Step 1: Generate prompts for Products values alone
        logger.info("Processing Products attribute", extra={
            "attribute": products_attr.attribute,
            "values_count": len(products_attr.values),
            "values": products_attr.values,
            "operation": "products_processing"
        })

        for product_value in products_attr.values:
            logger.info("Processing product value", extra={
                "product": product_value,
                "operation": "value_processing"
            })

            try:
                generated_prompts = generate_prompts_for_value(
                    client, product_value, product_category, args.num_prompts
                )

                for prompt_text in generated_prompts:
                    prompt_model = Prompt.create_new(
                        attribute=product_value,
                        attribute_value=None,
                        prompt=prompt_text
                    )
                    save_prompt(prompt_model, db_repo)
                    all_prompts.append(prompt_model)
                    logger.info("Prompt generated and saved", extra={
                        "product": product_value,
                        "prompt_preview": prompt_text[:100] + "..." if len(prompt_text) > 100 else prompt_text,
                        "prompt_length": len(prompt_text),
                        "operation": "prompt_generated"
                    })

            except Exception as e:
                logger.warning("Failed to generate prompts for product value", extra={
                    "product": product_value,
                    "error": str(e),
                    "operation": "prompt_generation_error"
                })
                continue

        # Step 2: Generate combinations based on interpolation depth
        # For depth=1: Product + Material, Product + Pieces (single attribute combinations)
        # For depth=2: Product + Material + Pieces (two attribute combinations)
        # etc.
        interpolation_depth = args.interpolation_depth

        # Limit depth to the number of available attributes
        max_depth = len(valid_other_attributes)
        if interpolation_depth > max_depth:
            logger.warning("Interpolation depth exceeds available attributes, capping", extra={
                "requested_depth": interpolation_depth,
                "max_depth": max_depth,
                "operation": "depth_capped"
            })
            interpolation_depth = max_depth

        # Generate combinations for each depth level from 1 to interpolation_depth
        for depth in range(1, interpolation_depth + 1):
            # Get all combinations of 'depth' attributes from other_attributes
            attr_combinations = list(itertools.combinations(valid_other_attributes, depth))

            logger.info("Processing attribute combinations at depth", extra={
                "depth": depth,
                "num_combinations": len(attr_combinations),
                "operation": "depth_processing"
            })

            for attr_combo in attr_combinations:
                # Get the values for each attribute in this combination
                attr_values_lists = [attr.values for attr in attr_combo]
                attr_names = [attr.attribute for attr in attr_combo]

                # Generate all value combinations (cartesian product)
                value_combinations = list(itertools.product(*attr_values_lists))

                logger.info("Processing attribute combination", extra={
                    "attributes": attr_names,
                    "num_value_combinations": len(value_combinations),
                    "operation": "attr_combo_processing"
                })

                # For each product and each value combination
                for product_value in products_attr.values:
                    for value_combo in value_combinations:
                        # Combine all attribute values with space separator
                        combined_attr_value = " ".join(value_combo)

                        logger.info("Processing interpolated value", extra={
                            "product": product_value,
                            "attr_values": value_combo,
                            "combined_attr_value": combined_attr_value,
                            "depth": depth,
                            "operation": "interpolated_value_processing"
                        })

                        try:
                            generated_prompts = generate_prompts_for_value(
                                client, product_value, product_category, args.num_prompts, combined_attr_value
                            )

                            for prompt_text in generated_prompts:
                                prompt_model = Prompt.create_new(
                                    attribute=product_value,
                                    attribute_value=combined_attr_value,
                                    prompt=prompt_text
                                )
                                save_prompt(prompt_model, db_repo)
                                all_prompts.append(prompt_model)
                                logger.info("Prompt generated and saved", extra={
                                    "product": product_value,
                                    "attr_value": combined_attr_value,
                                    "prompt_preview": prompt_text[:100] + "..." if len(prompt_text) > 100 else prompt_text,
                                    "prompt_length": len(prompt_text),
                                    "operation": "prompt_generated"
                                })

                        except Exception as e:
                            logger.warning("Failed to generate prompts for interpolated value", extra={
                                "product": product_value,
                                "combined_attr_value": combined_attr_value,
                                "error": str(e),
                                "operation": "prompt_generation_error"
                            })
                            continue

    finally:
        db_repo.close()

    logger.info("Prompt generation process completed successfully", extra={
        "total_prompts_generated": len(all_prompts),
        "product_category": product_category,
        "operation": "generation_complete"
    })


if __name__ == "__main__":
    main()
