#!/usr/bin/env python3
"""
ACP Test - Product Recommendation with OpenAI SDK
- Take product category and user query
- Use OpenAI API with web search to find the best recommendations
- Save the recommendations, sources and citations to database only
- Extract web search sources from response.output web_search_call items
- Extract URL citations from response.output message content annotations
- CSV export available via make export-csv
"""

import argparse
import os
import time
import unicodedata
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse

import openai
from dotenv import load_dotenv
from pydantic import BaseModel, field_validator

from logging_config import get_logger

from db.models import ACPQuery, Annotation, Product, Recommendation, Source
from db.postgresql import (
    PostgreSQLAnnotationRepository,
    PostgreSQLBrandRepository,
    PostgreSQLProductRepository,
    PostgreSQLPromptRepository,
    PostgreSQLQueryRepository,
    PostgreSQLRecommendationRepository,
    PostgreSQLSourceRepository,
)
from prompts import SHOPPER_ASSISTANT_SYSTEM_PROMPT

logger = get_logger(__name__)


class ProductRecommendation(BaseModel):
    rank: int
    product_model: str
    product_brand: str
    product_link: str
    reason: str
    
    @field_validator('product_model', 'product_brand', 'product_link', 'reason')
    @classmethod
    def sanitize_text_fields(cls, v: str) -> str:
        if not v:
            return v
        # Normalize Unicode to convert compatibility characters like NNBSP to regular spaces
        normalized = unicodedata.normalize('NFKC', v)
        # Clean up whitespace
        return ' '.join(normalized.split())

class ProductRecommendations(BaseModel):
    recommendations: list[ProductRecommendation]

class URLCitation(BaseModel):
    end_index: int
    start_index: int
    title: str
    url: str
    recommendation_ranks: list[int] = []

class UserQuery(BaseModel):
    id: str
    timestamp: int
    query: str
    prompt_id: str

    @classmethod
    def create(cls, query: str, prompt_id: str) -> 'UserQuery':
        """Create a new UserQuery instance with generated ID and current timestamp"""
        return cls(
            id=str(uuid.uuid4()),
            timestamp=int(time.time()),
            query=query,
            prompt_id=prompt_id
        )

def remove_query_params(url: str) -> str:
    """Remove query parameters from URL"""
    parsed_url = urlparse(url)
    return f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"

def get_recommendation_ranks_by_url_match(annotation_url: str, recommendations: list[ProductRecommendation]) -> list[int]:
    """
    Determine which recommendation ranks an annotation belongs to by matching URLs.
    Extracts URLs from the reason field (markdown format) and compares with annotation URL.
    Returns a list of all matching ranks.
    """
    import re

    clean_annotation_url = remove_query_params(annotation_url)
    matching_ranks = []

    for rec in recommendations:
        # Extract URLs from markdown format in reason field: [text](url)
        markdown_urls = re.findall(r'\[.*?\]\((https?://[^\)]+)\)', rec.reason)

        for url in markdown_urls:
            clean_rec_url = remove_query_params(url)
            if clean_annotation_url == clean_rec_url:
                matching_ranks.append(rec.rank)
                break  # No need to check other URLs in this recommendation

    return matching_ranks

def extract_sources(response) -> list[str]:
    sources = []

    for output_item in response.output:
        if output_item.type == "web_search_call" and output_item.action.type == "search":
            if output_item.action.sources:
                sources.extend(remove_query_params(source.url) for source in output_item.action.sources)

    return sources

def extract_annotations(response, recommendations: list[ProductRecommendation]) -> list[URLCitation]:
    annotations = []

    for output_item in response.output:
        if output_item.type == "message":
            for content in output_item.content:
                if content.type == "output_text":
                    for annotation in content.annotations:
                        if annotation.type == "url_citation":
                            recommendation_ranks = get_recommendation_ranks_by_url_match(
                                annotation.url, recommendations
                            )
                            annotations.append(URLCitation(
                                end_index=annotation.end_index,
                                start_index=annotation.start_index,
                                title=annotation.title,
                                url=remove_query_params(annotation.url),
                                recommendation_ranks=recommendation_ranks
                            ))

    return annotations

def get_prompt_text_by_id(prompt_id: str) -> str:
    """Get prompt text from database by prompt_id using PostgreSQL repository."""
    prompt_repo = PostgreSQLPromptRepository()
    try:
        logger.debug("Looking up prompt in database", extra={
            "prompt_id": prompt_id,
        })
        prompt_model = prompt_repo.get_prompt_by_id(prompt_id)
        if not prompt_model:
            logger.error("Prompt not found in database", extra={
                "prompt_id": prompt_id,
            })
            raise ValueError(f"Prompt with ID {prompt_id} not found in database")
        
        logger.debug("Prompt found in database", extra={
            "prompt_id": prompt_id,
            "prompt_length": len(prompt_model.prompt),
        })
        return prompt_model.prompt
    finally:
        prompt_repo.close()

def save_query(user_query: UserQuery, web_search_tool_config: dict, response):
    """Create and save query to database."""
    acp_query = ACPQuery.from_openai_response(
        prompt_id=user_query.prompt_id,
        web_search_config=web_search_tool_config,
        openai_response=response,
        query_id=user_query.id,
        timestamp=user_query.timestamp
    )

    # Save to DB
    try:
        db_repository = PostgreSQLQueryRepository()
        db_repository.save_query(acp_query)
        logger.debug("Query saved to database", extra={
            "query_id": user_query.id,
            "prompt_id": user_query.prompt_id,
            "response_id": response.id,
        })
        db_repository.close()
    except Exception as e:
        logger.warning("Failed to save query to database", extra={
            "query_id": user_query.id,
            "error": str(e),
        })

def save_sources(user_query: UserQuery, sources: list[str]):
    """Save web search sources to database"""

    # Convert source URLs to Source domain models
    source_models = []
    for position, url in enumerate(sources, 1):
        source_model = Source.create_new(
            query_id=user_query.id,
            url=url,
            source_position=position
        )
        source_models.append(source_model)

    # Save to database
    db_repo = PostgreSQLSourceRepository()
    try:
        db_repo.save_sources(source_models)
        logger.debug("Sources saved to database", extra={
            "query_id": user_query.id,
            "sources_count": len(source_models),
        })
    finally:
        db_repo.close()

def find_or_create_product(product_model: str, brand_name: str) -> Product:
    """Find or create a product in the database."""
    brand_repo = PostgreSQLBrandRepository()
    product_repo = PostgreSQLProductRepository()
    
    try:
        # Find or create brand
        brand = brand_repo.find_or_create_by_name(brand_name)
        logger.debug("Brand processed for product lookup", extra={
            "brand_name": brand_name,
            "brand_id": brand.id,
        })

        # Normalize product name and find or create product
        normalized_name = Product.normalize_name(product_model, brand.name)
        logger.debug("Product name normalized", extra={
            "original_name": product_model,
            "normalized_name": normalized_name,
            "brand_name": brand.name,
        })

        # Skip if normalization results in empty string
        if not normalized_name or not normalized_name.strip():
            raise ValueError(f"Normalization resulted in empty name for product_model='{product_model}', brand='{brand.name}'")

        # Try to find existing product
        product = product_repo.find_product_by_name(normalized_name, brand)
        
        if product:
            logger.debug("Found existing product", extra={
                "product_id": product.id,
                "product_name": product.name,
                "product_slug": product.slug,
            })
            
            # Check if we should add the original name as an alternative
            if not product.matches_any_name(product_model, brand.name):
                logger.debug("Adding original name as alternative", extra={
                    "product_id": product.id,
                    "original_name": product_model,
                })
                # Pass the normalized name since add_alternative_name expects pre-normalized input
                product_repo.add_alternative_name(product.id, normalized_name)
        else:
            # Create new product
            logger.debug("Creating new product", extra={
                "original_name": product_model,
                "normalized_name": normalized_name,
                "brand_name": brand.name,
            })
            
            product = Product.create_new(
                name=product_model,
                brand=brand
            )
            product_id = product_repo.save_product(product)
            product.id = product_id
            
            logger.debug("Created new product", extra={
                "product_id": product.id,
                "product_name": product.name,
                "product_slug": product.slug,
            })

        return product
        
    finally:
        brand_repo.close()
        product_repo.close()

def save_recommendations(user_query: UserQuery, recommendations: list[ProductRecommendation]):
    """Save product recommendations to database with product_id lookup"""

    # Convert ProductRecommendation to Recommendation domain models
    recommendation_models = []
    
    for rec in recommendations:
        try:
            # Find or create the product (which also handles brand creation)
            product = find_or_create_product(rec.product_model, rec.product_brand)
            
            logger.debug("Product processed for recommendation", extra={
                "product_id": product.id,
                "product_name": product.name,
                "brand_id": product.brand_id,
                "recommendation_rank": rec.rank,
            })

            # Create recommendation with product_id
            recommendation_model = Recommendation.create_new(
                query_id=user_query.id,
                rank=rec.rank,
                product_model=rec.product_model,
                product_brand_id=product.brand_id,
                product_link=rec.product_link,
                reason=rec.reason,
                product_id=product.id
            )
            recommendation_models.append(recommendation_model)

        except ValueError as e:
            logger.error("Failed to process recommendation", extra={
                "brand_name": rec.product_brand,
                "product_model": rec.product_model,
                "recommendation_rank": rec.rank,
                "error": str(e),
            })
            # Skip this recommendation but continue with others
            continue

    # Save to database
    db_repo = PostgreSQLRecommendationRepository()
    try:
        if recommendation_models:
            db_repo.save_recommendations(recommendation_models)
            logger.debug("Recommendations saved to database", extra={
                "query_id": user_query.id,
                "recommendations_count": len(recommendation_models),
                "brands_processed": list(set(rec.product_brand for rec in recommendations)),
                "products_processed": len(recommendation_models),
            })
        else:
            logger.warning("No valid recommendations to save", extra={
                "query_id": user_query.id,
            })
    finally:
        db_repo.close()

def save_annotations(user_query: UserQuery, annotations: list[URLCitation]):
    """Save URL annotations to database"""

    # Convert URLCitation to Annotation domain models
    annotation_models = []
    for ann in annotations:
        annotation_model = Annotation.create_new(
            query_id=user_query.id,
            url=ann.url,
            start_index=ann.start_index,
            end_index=ann.end_index,
            title=ann.title,
            recommendation_ranks=ann.recommendation_ranks if hasattr(ann, 'recommendation_ranks') else []
        )
        annotation_models.append(annotation_model)

    # Save to database
    db_repo = PostgreSQLAnnotationRepository()
    try:
        db_repo.save_annotations(annotation_models)
        logger.debug("Annotations saved to database", extra={
            "query_id": user_query.id,
            "annotations_count": len(annotation_models),
        })
    finally:
        db_repo.close()


def configure_and_run_llm(product_category: str, user_query: UserQuery) -> tuple:
    """Configure OpenAI client and run the LLM call."""
    client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
    
    logger.info("Starting OpenAI API call", extra={
        "query_id": user_query.id,
        "product_category": product_category,
    })

    # Web search tool configuration
    web_search_tool_config = {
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

    response = client.responses.parse(
        model="gpt-4o",
        tools=[web_search_tool_config],
        input=[
            {
                "role": "system",
                "content": SHOPPER_ASSISTANT_SYSTEM_PROMPT.format(product_category=product_category)
            },
            {
                "role": "user",
                "content": user_query.query
            }
        ],
        text_format=ProductRecommendations,
        include=["web_search_call.action.sources"],
        store=False,  # do not store the state of the conversations in openai
        temperature=0.7,
        tool_choice="required"
    )
    
    logger.info("OpenAI API call completed", extra={
        "query_id": user_query.id,
        "response_id": response.id,
        "response_status": response.status
    })

    return response, web_search_tool_config

def log_results(user_query: UserQuery, response, product_recommendations: ProductRecommendations, sources: list[str], annotations: list[URLCitation]):
    """Log all results with structured data."""
    logger.info("Query completed successfully", extra={
        "query_id": user_query.id,
        "query_text": user_query.query,
        "response_id": response.id,
        "response_status": response.status,
        "recommendations_count": len(product_recommendations.recommendations),
        "sources_count": len(sources),
        "annotations_count": len(annotations),
    })

    # Log recommendations with details
    for rec in product_recommendations.recommendations:
        logger.info("Product recommendation generated", extra={
            "query_id": user_query.id,
            "rank": rec.rank,
            "product_model": rec.product_model,
            "product_brand": rec.product_brand,
            "product_link": rec.product_link,
        })

    # Log sources summary
    if sources:
        logger.info("Web search sources collected", extra={
            "query_id": user_query.id,
            "sources_count": len(sources),
        })

    # Log annotations summary
    if annotations:
        logger.info("URL annotations processed", extra={
            "query_id": user_query.id,
            "annotations_count": len(annotations),
        })


def process_single_query(product_category: str, query: str, prompt_id: str) -> None:
    """Process a single query and save results."""
    user_query = UserQuery.create(query, prompt_id)

    # Configure and run LLM calls
    response, web_search_tool_config = configure_and_run_llm(product_category, user_query)

    # Parse the response into their objects
    product_recommendations = response.output_parsed
    sources = extract_sources(response)
    annotations = extract_annotations(response, product_recommendations.recommendations)

    # Save to database
    save_query(user_query, web_search_tool_config, response)
    save_recommendations(user_query, product_recommendations.recommendations)
    save_sources(user_query, sources)
    save_annotations(user_query, annotations)

    # Log results
    log_results(user_query, response, product_recommendations, sources, annotations)

def get_all_prompts():
    """Get all prompts from database."""
    prompt_repo = PostgreSQLPromptRepository()
    try:
        return prompt_repo.get_all_prompts()
    finally:
        prompt_repo.close()


def main():
    """Main function following the specified order."""
    # Parse arguments
    parser = argparse.ArgumentParser(description="Generate product recommendations using OpenAI with web search")
    parser.add_argument(
        "product_category",
        help="Product category (e.g., 'running shoes', 'smartphones', 'laptops')"
    )
    parser.add_argument(
        "--prompt-id",
        type=str,
        help="UUID of the prompt to use from the prompts table"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Run all prompts from the database (overrides --prompt-id)"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit the number of prompts to process when using --all (default: no limit)"
    )
    args = parser.parse_args()

    # Validate that either --prompt-id or --all is provided
    if not args.all and not args.prompt_id:
        parser.error("Either --prompt-id or --all must be provided")

    load_dotenv()

    if args.all:
        # Run all prompts in parallel
        prompts = get_all_prompts()
        if args.limit:
            prompts = prompts[:args.limit]
        total_prompts = len(prompts)
        concurrency = 5

        logger.info("Running all prompts in parallel", extra={
            "total_prompts": total_prompts,
            "limit": args.limit,
            "concurrency": concurrency,
            "product_category": args.product_category,
        })

        completed = 0
        failed = 0

        with ThreadPoolExecutor(max_workers=concurrency) as executor:
            # Submit all tasks
            futures = {
                executor.submit(
                    process_single_query,
                    args.product_category,
                    prompt.prompt,
                    str(prompt.prompt_id)
                ): prompt
                for prompt in prompts
            }

            # Process as they complete
            for future in as_completed(futures):
                prompt = futures[future]
                try:
                    future.result()
                    completed += 1
                    logger.info("Prompt processed successfully", extra={
                        "prompt_id": str(prompt.prompt_id),
                        "prompt_preview": prompt.prompt[:50] + "..." if len(prompt.prompt) > 50 else prompt.prompt,
                        "progress": f"{completed + failed}/{total_prompts}",
                        "completed": completed,
                        "failed": failed,
                    })
                except Exception as e:
                    failed += 1
                    logger.error("Failed to process prompt", extra={
                        "prompt_id": str(prompt.prompt_id),
                        "error": str(e),
                        "progress": f"{completed + failed}/{total_prompts}",
                        "completed": completed,
                        "failed": failed,
                    })

        logger.info("All prompts processing completed", extra={
            "total_prompts": total_prompts,
            "completed": completed,
            "failed": failed,
            "product_category": args.product_category,
        })
    else:
        # Run single prompt
        try:
            prompt_text = get_prompt_text_by_id(args.prompt_id)
            logger.info("Prompt retrieved successfully", extra={
                "prompt_id": args.prompt_id,
                "prompt_preview": prompt_text[:100] + "..." if len(prompt_text) > 100 else prompt_text,
            })

            logger.info("Starting query processing", extra={
                "product_category": args.product_category,
                "prompt_id": args.prompt_id,
            })

            process_single_query(args.product_category, prompt_text, args.prompt_id)
            logger.info("Query processing completed successfully", extra={
                "product_category": args.product_category,
                "prompt_id": args.prompt_id,
            })

        except ValueError as e:
            logger.error("Validation error occurred", extra={
                "error": str(e),
                "prompt_id": args.prompt_id,
            })
            return
        except Exception as e:
            logger.error("Unexpected error during query processing", extra={
                "error": str(e),
                "prompt_id": args.prompt_id,
                "product_category": args.product_category,
            })
            return

if __name__ == "__main__":
    main()
