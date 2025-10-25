#!/usr/bin/env python3
"""
Data Management Script

Provides database management operations using existing repositories.
"""

import argparse
import sys

from dotenv import load_dotenv

from logging_config import get_logger
from db.postgresql import PostgreSQLBrandRepository

logger = get_logger(__name__)


class BrandManager:
    """Manages brand-related data operations."""
    
    def __init__(self):
        self.brand_repo = PostgreSQLBrandRepository()
    
    def close(self):
        """Close database connections."""
        if self.brand_repo:
            self.brand_repo.close()
    
    def merge_brands(self, from_brand_id: int, to_brand_id: int, force: bool = False):
        """
        Merge two brands by moving all references from one to another.
        
        Args:
            from_brand_id: Brand ID to merge from (will be deleted)
            to_brand_id: Brand ID to merge into (will be kept)
            force: Skip confirmation dialog if True
        """
        try:
            # Get both brands
            from_brand = self.brand_repo.get_brand_by_id(from_brand_id)
            to_brand = self.brand_repo.get_brand_by_id(to_brand_id)
            
            if not from_brand:
                raise ValueError(f"Source brand ID {from_brand_id} not found")
            if not to_brand:
                raise ValueError(f"Target brand ID {to_brand_id} not found")
            
            # Show confirmation dialog unless force is used
            if not force:
                if not self._confirm_merge(from_brand, to_brand):
                    logger.info("Brand merge cancelled by user")
                    return
                
            logger.info("Starting brand merge operation", extra={
                "from_brand_id": from_brand_id,
                "from_brand_name": from_brand.name,
                "to_brand_id": to_brand_id,
                "to_brand_name": to_brand.name,
            })
            
            # Add from_brand name to to_brand alternative names
            self._add_alternative_name(from_brand, to_brand_id)
            
            # Update all recommendations to point to target brand
            self._update_recommendations(from_brand_id, to_brand_id)
            
            # Verify no references exist
            self._verify_no_references(from_brand_id)

            # Delete the source brand
            self.brand_repo.delete_brand(from_brand_id)
            
            logger.info("Brand merge completed successfully", extra={
                "from_brand_id": from_brand_id,
                "to_brand_id": to_brand_id,
            })
            
        except Exception as e:
            logger.error("Brand merge failed", extra={
                "from_brand_id": from_brand_id,
                "to_brand_id": to_brand_id,
                "error": str(e),
            })
            raise
    
    def _add_alternative_name(self, from_brand, to_brand_id: int):
        """Add from_brand name to to_brand alternative names if not already exists."""
        added = self.brand_repo.add_alternative_name(to_brand_id, from_brand.name)
        
        if added:
            logger.debug("Added alternative name", extra={
                "to_brand_id": to_brand_id,
                "added_name": from_brand.name,
            })
        else:
            logger.debug("Alternative name already exists, skipping", extra={
                "to_brand_id": to_brand_id,
                "alternative_name": from_brand.name,
            })
    
    def _update_recommendations(self, from_brand_id: int, to_brand_id: int):
        """Update all recommendations to point to target brand."""
        conn = self.brand_repo._get_connection()
        
        # Update recommendations
        update_query = """
            UPDATE recommendations 
            SET product_brand_id = %s, updated_at = NOW()
            WHERE product_brand_id = %s
        """
        
        try:
            with conn.cursor() as cursor:
                cursor.execute(update_query, (to_brand_id, from_brand_id))
                updated_count = cursor.rowcount
                conn.commit()
                
            logger.info("Updated recommendations", extra={
                "from_brand_id": from_brand_id,
                "to_brand_id": to_brand_id,
                "recommendations_updated": updated_count,
            })
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to update recommendations: {e}")
            raise
    
    def _verify_no_references(self, brand_id: int):
        """Verify no references to brand exist in related tables."""
        conn = self.brand_repo._get_connection()
        
        check_query = "SELECT COUNT(*) FROM recommendations WHERE product_brand_id = %s"
        
        with conn.cursor() as cursor:
            cursor.execute(check_query, (brand_id,))
            result = cursor.fetchone()
            count = result['count']
            
        if count > 0:
            raise ValueError(f"Brand {brand_id} still has {count} recommendation references")
            
        logger.debug("Verified no references remain", extra={
            "brand_id": brand_id,
        })
    
    def _confirm_merge(self, from_brand, to_brand) -> bool:
        """Show confirmation dialog for brand merge operation."""
        print("\n" + "="*80)
        print("BRAND MERGE CONFIRMATION")
        print("="*80)
        
        print(f"\nSOURCE BRAND (will be deleted):")
        print(f"  ID: {from_brand.id}")
        print(f"  Name: {from_brand.name}")
        print(f"  Slug: {from_brand.slug}")
        if from_brand.alternative_names:
            print(f"  Alternative names: {', '.join(from_brand.alternative_names)}")
        else:
            print("  Alternative names: (none)")
        
        print(f"\nTARGET BRAND (will be kept):")
        print(f"  ID: {to_brand.id}")
        print(f"  Name: {to_brand.name}")
        print(f"  Slug: {to_brand.slug}")
        if to_brand.alternative_names:
            print(f"  Alternative names: {', '.join(to_brand.alternative_names)}")
        else:
            print("  Alternative names: (none)")
        
        print(f"\nOPERATION:")
        print(f"  - All recommendations pointing to '{from_brand.name}' will be updated to point to '{to_brand.name}'")
        print(f"  - '{from_brand.name}' will be added as alternative name to '{to_brand.name}'")
        print(f"  - Brand '{from_brand.name}' (ID: {from_brand.id}) will be DELETED")
        
        print("\n" + "="*80)
        
        while True:
            response = input("Continue with merge? [y/N]: ").strip().lower()
            if response in ['y', 'yes']:
                return True
            elif response in ['n', 'no', '']:
                return False
            else:
                print("Please enter 'y' or 'n'")
                continue


def main():
    """Main function with CLI interface."""
    parser = argparse.ArgumentParser(description="Data management operations")
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Brand merge command
    merge_parser = subparsers.add_parser('brand-merge', help='Merge two brands')
    merge_parser.add_argument('--from', dest='from_brand_id', type=int, required=True,
                             help='Source brand ID (will be deleted)')
    merge_parser.add_argument('--to', dest='to_brand_id', type=int, required=True,
                             help='Target brand ID (will be kept)')
    merge_parser.add_argument('--force', action='store_true',
                             help='Skip confirmation dialog and proceed automatically')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    load_dotenv()
    
    if args.command == 'brand-merge':
        if args.from_brand_id == args.to_brand_id:
            logger.error("Cannot merge brand with itself")
            sys.exit(1)
            
        brand_manager = BrandManager()
        try:
            brand_manager.merge_brands(args.from_brand_id, args.to_brand_id, args.force)
            logger.info("Brand merge operation completed successfully")
        except Exception as e:
            logger.error(f"Brand merge operation failed: {e}")
            sys.exit(1)
        finally:
            brand_manager.close()


if __name__ == "__main__":
    main()