#!/usr/bin/env python3
"""
Data Management Script

Provides database management operations using existing repositories.
"""

import argparse
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field

from dotenv import load_dotenv
from rapidfuzz import fuzz

from db.postgresql import PostgreSQLBrandRepository
from logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class DuplicateGroup:
    """Represents a group of duplicate brand names."""

    main_id: int
    main_name: str
    alternatives: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "main_id": self.main_id,
            "main_name": self.main_name,
            "alternative_ids": [alt["id"] for alt in self.alternatives],
            "alternative_names": [alt["name"] for alt in self.alternatives],
            "all_ids": [self.main_id] + [alt["id"] for alt in self.alternatives],
        }


class BrandManager:
    """Manages brand-related data operations."""
    
    def __init__(self):
        self.brand_repo = PostgreSQLBrandRepository()
    
    def close(self):
        """Close database connections."""
        if self.brand_repo:
            self.brand_repo.close()

    @staticmethod
    def _normalize_brand_name(name: str) -> str:
        """
        Normalize brand name for comparison.

        Removes:
        - Parenthetical suffixes like (via X), (3D print), (Etsy)
        - Common noise words: via, etsy, amazon, ebay, 3d, printed, pla, etc.
        - Non-alphanumeric characters
        """
        # Remove parenthetical content
        normalized = re.sub(r"\s*\([^)]*\)\s*", "", name)
        # Remove "via X" patterns
        normalized = re.sub(r"\s+via\s+.*$", "", normalized, flags=re.IGNORECASE)
        # Remove slash patterns like "X / Y" - keep only first part
        if "/" in normalized:
            normalized = normalized.split("/")[0]
        # Convert to lowercase and remove non-alphanumeric
        normalized = re.sub(r"[^a-z0-9]", "", normalized.lower())
        return normalized.strip()

    @staticmethod
    def _select_main_brand(brands: list[tuple[int, str]]) -> tuple[int, str]:
        """
        Select the best canonical name from a group of duplicates.

        Prefers:
        1. Shortest name without parenthetical suffixes
        2. Names without "via", "etsy", slashes, etc.
        3. Original casing with proper spacing
        """
        scored = []
        for brand_id, name in brands:
            score = 0
            # Penalize parenthetical content
            if "(" in name:
                score -= 10
            # Penalize "via" patterns
            if re.search(r"\bvia\b", name, re.IGNORECASE):
                score -= 10
            # Penalize slashes
            if "/" in name:
                score -= 5
            # Penalize very long names
            score -= len(name) * 0.1
            # Prefer names with proper casing (not all lowercase)
            if name != name.lower() and name != name.upper():
                score += 2
            # Prefer names with spaces (readable)
            if " " in name and "(" not in name:
                score += 3
            scored.append((score, brand_id, name))

        # Sort by score descending, then by ID ascending (older = more canonical)
        scored.sort(key=lambda x: (-x[0], x[1]))
        return (scored[0][1], scored[0][2])

    def find_duplicate_brands(
        self, threshold: int = 80, output_format: str = "text"
    ) -> list[DuplicateGroup]:
        """
        Find duplicate/similar brand names using multiple matching strategies.

        Args:
            threshold: Minimum similarity score (0-100) for fuzzy matching
            output_format: Output format - 'text', 'json', or 'silent'

        Returns:
            List of DuplicateGroup objects
        """
        brands = self.brand_repo.get_all_brands()
        brand_data = [(b.id, b.name) for b in brands]

        if output_format != "json":
            logger.info(f"Analyzing {len(brand_data)} brands for duplicates...")

        # Step 1: Group by normalized name (exact matches after normalization)
        normalized_groups: dict[str, list[tuple[int, str]]] = defaultdict(list)
        for brand_id, name in brand_data:
            normalized = self._normalize_brand_name(name)
            if normalized:  # Skip empty normalized names
                normalized_groups[normalized].append((brand_id, name))

        # Step 2: Find groups with multiple brands (exact normalized matches)
        duplicate_groups: list[DuplicateGroup] = []
        used_ids: set[int] = set()

        for normalized, group_brands in normalized_groups.items():
            if len(group_brands) > 1:
                main_id, main_name = self._select_main_brand(group_brands)
                alternatives = [
                    {"id": bid, "name": bname}
                    for bid, bname in group_brands
                    if bid != main_id
                ]
                duplicate_groups.append(
                    DuplicateGroup(
                        main_id=main_id, main_name=main_name, alternatives=alternatives
                    )
                )
                used_ids.update(bid for bid, _ in group_brands)

        # Step 3: Fuzzy match remaining brands using token_set_ratio
        remaining = [
            (bid, name) for bid, name in brand_data if bid not in used_ids
        ]

        for i, (id1, name1) in enumerate(remaining):
            if id1 in used_ids:
                continue

            # Find similar brands
            similar = [(id1, name1)]
            norm1 = self._normalize_brand_name(name1)

            for id2, name2 in remaining[i + 1 :]:
                if id2 in used_ids:
                    continue

                norm2 = self._normalize_brand_name(name2)

                # Use token_set_ratio for fuzzy matching (handles word reordering)
                score = fuzz.token_set_ratio(norm1, norm2)
                if score >= threshold:
                    similar.append((id2, name2))
                    used_ids.add(id2)

            if len(similar) > 1:
                used_ids.add(id1)
                main_id, main_name = self._select_main_brand(similar)
                alternatives = [
                    {"id": bid, "name": bname}
                    for bid, bname in similar
                    if bid != main_id
                ]
                duplicate_groups.append(
                    DuplicateGroup(
                        main_id=main_id, main_name=main_name, alternatives=alternatives
                    )
                )

        # Sort by number of duplicates (most first)
        duplicate_groups.sort(key=lambda g: len(g.alternatives), reverse=True)

        # Output results
        if output_format == "json":
            print(json.dumps([g.to_dict() for g in duplicate_groups], indent=2))
        elif output_format == "text":
            self._print_duplicate_report(duplicate_groups)

        return duplicate_groups

    def _print_duplicate_report(self, groups: list[DuplicateGroup]):
        """Print a human-readable duplicate report."""
        total_duplicates = sum(len(g.alternatives) for g in groups)
        print("\n" + "=" * 80)
        print("BRAND DUPLICATE ANALYSIS REPORT")
        print("=" * 80)
        print(f"\nFound {len(groups)} duplicate groups with {total_duplicates} total duplicates")
        print(f"These can be merged to reduce brands by {total_duplicates}\n")

        for i, group in enumerate(groups, 1):
            print(f"\n{'─' * 60}")
            print(f"Group {i}: {len(group.alternatives) + 1} brands")
            print(f"{'─' * 60}")
            print(f"  MAIN:  [{group.main_id:>5}] {group.main_name}")
            for alt in group.alternatives:
                print(f"  ALT:   [{alt['id']:>5}] {alt['name']}")
            print(f"  IDs:   {[group.main_id] + [a['id'] for a in group.alternatives]}")

        print("\n" + "=" * 80)
        print(f"Summary: {len(groups)} groups, {total_duplicates} brands to merge")
        print("=" * 80 + "\n")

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

            # Update all products to point to target brand
            self._update_products(from_brand_id, to_brand_id)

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

    def _update_products(self, from_brand_id: int, to_brand_id: int):
        """Update all products to point to target brand."""
        conn = self.brand_repo._get_connection()

        update_query = """
            UPDATE product
            SET brand_id = %s, updated_at = NOW()
            WHERE brand_id = %s
        """

        try:
            with conn.cursor() as cursor:
                cursor.execute(update_query, (to_brand_id, from_brand_id))
                updated_count = cursor.rowcount
                conn.commit()

            logger.info("Updated products", extra={
                "from_brand_id": from_brand_id,
                "to_brand_id": to_brand_id,
                "products_updated": updated_count,
            })
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to update products: {e}")
            raise

    def _verify_no_references(self, brand_id: int):
        """Verify no references to brand exist in related tables."""
        conn = self.brand_repo._get_connection()

        with conn.cursor() as cursor:
            # Check recommendations
            cursor.execute(
                "SELECT COUNT(*) FROM recommendations WHERE product_brand_id = %s",
                (brand_id,)
            )
            rec_count = cursor.fetchone()['count']

            # Check products
            cursor.execute(
                "SELECT COUNT(*) FROM product WHERE brand_id = %s",
                (brand_id,)
            )
            prod_count = cursor.fetchone()['count']

        if rec_count > 0:
            raise ValueError(f"Brand {brand_id} still has {rec_count} recommendation references")
        if prod_count > 0:
            raise ValueError(f"Brand {brand_id} still has {prod_count} product references")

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

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Brand duplicate finder command
    dup_parser = subparsers.add_parser(
        "brand-duplicate-finder", help="Find duplicate/similar brand names"
    )
    dup_parser.add_argument(
        "--threshold",
        type=int,
        default=80,
        help="Minimum similarity score (0-100) for fuzzy matching (default: 80)",
    )
    dup_parser.add_argument(
        "--format",
        dest="output_format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )

    # Brand merge command
    merge_parser = subparsers.add_parser("brand-merge", help="Merge two brands")
    merge_parser.add_argument(
        "--from",
        dest="from_brand_id",
        type=int,
        required=True,
        help="Source brand ID (will be deleted)",
    )
    merge_parser.add_argument(
        "--to",
        dest="to_brand_id",
        type=int,
        required=True,
        help="Target brand ID (will be kept)",
    )
    merge_parser.add_argument(
        "--force",
        action="store_true",
        help="Skip confirmation dialog and proceed automatically",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    load_dotenv()

    if args.command == "brand-duplicate-finder":
        brand_manager = BrandManager()
        try:
            brand_manager.find_duplicate_brands(
                threshold=args.threshold, output_format=args.output_format
            )
        except Exception as e:
            logger.error(f"Brand duplicate finder failed: {e}")
            sys.exit(1)
        finally:
            brand_manager.close()

    elif args.command == "brand-merge":
        if args.from_brand_id == args.to_brand_id:
            logger.error("Cannot merge brand with itself")
            sys.exit(1)

        brand_manager = BrandManager()
        try:
            brand_manager.merge_brands(
                args.from_brand_id, args.to_brand_id, args.force
            )
            logger.info("Brand merge operation completed successfully")
        except Exception as e:
            logger.error(f"Brand merge operation failed: {e}")
            sys.exit(1)
        finally:
            brand_manager.close()


if __name__ == "__main__":
    main()