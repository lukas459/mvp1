#!/usr/bin/env python3
"""
Product Migration Script

This script migrates existing recommendations to link them with products in the product table.
For each recommendation:
1. Gets the product_model name and product_brand_id
2. Tries to find the product using the smart find_product_by_name method
3. If not found, creates a new product record
4. Updates the recommendation with the product_id

Usage:
    python product_migration.py [-n NUMBER_OF_ITEMS]

Arguments:
    -n, --number    Number of recommendations to process (default: all)
"""

import argparse
import logging
import sys
from typing import Optional

from dotenv import load_dotenv

from db.interfaces import BrandRepository, ProductRepository, RecommendationRepository
from db.models import Brand, Product, Recommendation
from db.postgresql import (
    PostgreSQLBrandRepository,
    PostgreSQLProductRepository,
    PostgreSQLRecommendationRepository,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ProductMigrator:
    """Handles the migration of recommendations to link with products."""
    
    def __init__(
        self,
        brand_repo: BrandRepository,
        product_repo: ProductRepository,
        recommendation_repo: RecommendationRepository
    ):
        self.brand_repo = brand_repo
        self.product_repo = product_repo
        self.recommendation_repo = recommendation_repo
        
        # Statistics
        self.processed_count = 0
        self.products_found = 0
        self.products_created = 0
        self.alternative_names_added = 0
        self.recommendations_updated = 0
        self.errors = 0

    def migrate_recommendations(self, limit: Optional[int] = None) -> None:
        """
        Migrate recommendations to link with products.
        
        Args:
            limit: Optional limit on number of recommendations to process
        """
        logger.info(f"Starting product migration{' (limit: ' + str(limit) + ')' if limit else ''}")
        
        try:
            # Get recommendations that don't have product_id set
            recommendations = self._get_recommendations_without_product_id(limit)
            
            if not recommendations:
                logger.info("No recommendations found that need migration")
                return
            
            logger.info(f"Found {len(recommendations)} recommendations to migrate")
            
            for recommendation_data in recommendations:
                try:
                    self._process_recommendation(recommendation_data)
                    self.processed_count += 1
                    
                    if self.processed_count % 10 == 0:
                        logger.info(f"Processed {self.processed_count} recommendations...")
                        
                except Exception as e:
                    logger.error(f"Error processing recommendation {recommendation_data.get('recommendation_id')}: {e}")
                    self.errors += 1
                    continue
            
            self._print_summary()
            
        except Exception as e:
            logger.error(f"Migration failed: {e}")
            sys.exit(1)

    def _get_recommendations_without_product_id(self, limit: Optional[int]) -> list[dict]:
        """Get recommendations that don't have product_id set."""
        # We'll need to add this method to the recommendation repository
        # For now, let's implement it directly with SQL
        conn = self.recommendation_repo._get_connection()
        
        query = """
            SELECT * FROM recommendations 
            WHERE product_id IS NULL
            ORDER BY created_at ASC
        """
        
        if limit:
            query += f" LIMIT {limit}"
        
        with conn.cursor() as cursor:
            cursor.execute(query)
            return [dict(row) for row in cursor.fetchall()]

    def _process_recommendation(self, recommendation_data: dict) -> None:
        """Process a single recommendation to link it with a product."""
        product_model = recommendation_data['product_model']
        product_brand_id = recommendation_data['product_brand_id']
        recommendation_id = recommendation_data['recommendation_id']
        
        logger.debug(f"Processing recommendation {recommendation_id}: {product_model} (brand: {product_brand_id})")
        
        # Get the brand model first
        brand = self.brand_repo.get_brand_by_id(product_brand_id)
        if not brand:
            logger.error(f"Brand with ID {product_brand_id} not found")
            self.errors += 1
            return
        
        logger.debug(f"Found brand: {brand.name} (ID: {brand.id})")
        
        # Normalize the product name using the brand
        normalized_name = Product.normalize_name(product_model, brand.name)
        logger.debug(f"Normalized name: '{product_model}' -> '{normalized_name}' (removed brand: '{brand.name}')")
        
        # Skip if normalization results in empty string
        if not normalized_name or not normalized_name.strip():
            logger.warning(f"Skipping recommendation {recommendation_id}: normalization resulted in empty name for '{product_model}' (brand: '{brand.name}')")
            self.errors += 1
            return
        
        # Try to find existing product using smart matching with pre-normalized name
        product = self.product_repo.find_product_by_name(normalized_name, brand)
        
        if product:
            logger.debug(f"Found existing product: {product.name} (ID: {product.id}, slug: {product.slug})")
            self.products_found += 1
            
            # Check if we should add the original name as an alternative if it's different
            if not product.matches_any_name(product_model, brand.name):
                logger.debug(f"Adding '{product_model}' as alternative name for product {product.id}")
                # Normalize the original name before adding as alternative
                normalized_original = Product.normalize_name(product_model, brand.name)
                if self.product_repo.add_alternative_name(product.id, normalized_original):
                    self.alternative_names_added += 1
        else:
            # Create new product
            logger.debug(f"Creating new product from: {product_model}")
            product = self._create_product(product_model, brand)
            self.products_created += 1
        
        # Update recommendation with product_id
        self._update_recommendation_product_id(recommendation_id, product.id)
        self.recommendations_updated += 1

    def _create_product(self, product_name: str, brand: 'Brand') -> Product:
        """Create a new product record using Product model normalization."""
        # Create product using the model's factory method with Brand model
        # This will automatically normalize the name (including brand removal) and generate a slug
        product = Product.create_new(
            name=product_name,
            brand=brand
        )
        
        # Save to database
        product_id = self.product_repo.save_product(product)
        
        # Update the product instance with the saved ID
        product.id = product_id
        
        logger.debug(f"Created product: '{product.name}' (ID: {product_id}, slug: '{product.slug}', brand: '{brand.name}')")
        logger.debug(f"Original input: '{product_name}' -> Normalized: '{product.name}'")
        
        return product

    def _update_recommendation_product_id(self, recommendation_id: str, product_id: int) -> None:
        """Update a recommendation with the product_id."""
        conn = self.recommendation_repo._get_connection()
        
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    UPDATE recommendations 
                    SET product_id = %s, updated_at = NOW()
                    WHERE recommendation_id = %s
                """, (product_id, recommendation_id))
                conn.commit()
                
                logger.debug(f"Updated recommendation {recommendation_id} with product_id {product_id}")
                
        except Exception as e:
            conn.rollback()
            raise e

    def _print_summary(self) -> None:
        """Print migration summary statistics."""
        logger.info("=== Migration Summary ===")
        logger.info(f"Recommendations processed: {self.processed_count}")
        logger.info(f"Products found (existing): {self.products_found}")
        logger.info(f"Products created (new): {self.products_created}")
        logger.info(f"Alternative names added: {self.alternative_names_added}")
        logger.info(f"Recommendations updated: {self.recommendations_updated}")
        logger.info(f"Errors: {self.errors}")
        
        if self.errors > 0:
            logger.warning(f"Migration completed with {self.errors} errors")
        else:
            logger.info("Migration completed successfully!")


def main():
    """Main function to run the product migration."""
    parser = argparse.ArgumentParser(
        description="Migrate recommendations to link with products",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python product_migration.py                 # Process all recommendations
    python product_migration.py -n 100         # Process first 100 recommendations
    python product_migration.py --number 50    # Process first 50 recommendations
        """
    )
    
    parser.add_argument(
        '-n', '--number',
        type=int,
        help='Number of recommendations to process (default: all)',
        metavar='N'
    )
    
    args = parser.parse_args()
    
    # Load environment variables
    load_dotenv()
    
    # Validate arguments
    if args.number is not None and args.number <= 0:
        logger.error("Number of items must be greater than 0")
        sys.exit(1)
    
    # Initialize repositories
    try:
        brand_repo = PostgreSQLBrandRepository()
        product_repo = PostgreSQLProductRepository()
        recommendation_repo = PostgreSQLRecommendationRepository()
        
        # Create migrator and run migration
        migrator = ProductMigrator(brand_repo, product_repo, recommendation_repo)
        migrator.migrate_recommendations(limit=args.number)
        
    except KeyboardInterrupt:
        logger.info("Migration interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        sys.exit(1)
    finally:
        # Close database connections
        try:
            brand_repo.close()
            product_repo.close()
            recommendation_repo.close()
        except:
            pass


if __name__ == "__main__":
    main()