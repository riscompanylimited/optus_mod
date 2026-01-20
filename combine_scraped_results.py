#!/usr/bin/env python3
"""
Combine all scraped batch files into single retailer files.

This script combines all batch JSON files from scraped_urls/{retailer}/ 
into a single product_detail/{retailer}.json file for each retailer.

Usage:
    python combine_scraped_results.py
    python combine_scraped_results.py --retailer boonthavorn
"""

import json
import argparse
from pathlib import Path
from typing import List, Dict, Any

def combine_retailer_batches(retailer: str, scraped_dir: Path, output_dir: Path) -> bool:
    """Combine all batch files for a retailer into a single file."""
    
    retailer_dir = scraped_dir / retailer
    if not retailer_dir.exists():
        print(f"⚠️  No directory found for {retailer}")
        return False
    
    # Find all batch JSON files
    batch_files = sorted(retailer_dir.glob(f"{retailer}_batch_*.json"))
    
    if not batch_files:
        print(f"⚠️  No batch files found for {retailer}")
        return False
    
    print(f"\n📦 Processing {retailer}:")
    print(f"   📄 Found {len(batch_files)} batch file(s)")
    
    # Check if output file already exists
    output_file = output_dir / f"{retailer}.json"
    existing_products = []
    product_urls = set()  # Track unique URLs to avoid duplicates
    
    if output_file.exists():
        try:
            with open(output_file, 'r', encoding='utf-8') as f:
                existing_products = json.load(f)
                for product in existing_products:
                    # Try both 'url' and 'product_url' fields
                    url = product.get('url') or product.get('product_url', '')
                    if url:
                        product_urls.add(url)
            print(f"   📊 Found {len(existing_products):,} existing products")
        except Exception as e:
            print(f"   ⚠️  Could not load existing file: {e}")
    
    # Start with existing products
    all_products = existing_products.copy()
    new_count = 0
    error_count = 0
    empty_count = 0
    
    for batch_file in batch_files:
        try:
            with open(batch_file, 'r', encoding='utf-8') as f:
                batch_products = json.load(f)
                
                if not batch_products:
                    empty_count += 1
                    continue
                
                # Filter duplicates based on product_url or url
                for product in batch_products:
                    # Try both 'url' and 'product_url' fields
                    url = product.get('url') or product.get('product_url', '')
                    if url and url not in product_urls:
                        all_products.append(product)
                        product_urls.add(url)
                        new_count += 1
                    
        except Exception as e:
            print(f"   ⚠️  Error reading {batch_file.name}: {e}")
            error_count += 1
            continue
    
    if error_count > 0:
        print(f"   ⚠️  Failed to read {error_count} batch file(s)")
    if empty_count > 0:
        print(f"   ⚠️  Found {empty_count} empty batch file(s)")
    
    if not all_products:
        print(f"   ⚠️  No products found in batch files")
        return False
    
    # Save combined file
    output_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(all_products, f, ensure_ascii=False, indent=2)
        
        if new_count > 0:
            print(f"   ✅ Added {new_count:,} new products (total: {len(all_products):,})")
        else:
            print(f"   ℹ️  No new products found (total: {len(all_products):,})")
        print(f"   💾 Saved to: {output_file}")
        return True
        
    except Exception as e:
        print(f"   ❌ Error saving combined file: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description='Combine scraped batch files into single retailer files'
    )
    parser.add_argument(
        '--retailer',
        type=str,
        help='Process only specific retailer (e.g., boonthavorn)'
    )
    parser.add_argument(
        '--scraped-dir',
        type=Path,
        default=Path('scraped_urls'),
        help='Directory containing scraped batch files (default: scraped_urls)'
    )
    parser.add_argument(
        '--output-dir',
        type=Path,
        default=Path('product_detail'),
        help='Output directory for combined files (default: product_detail)'
    )
    
    args = parser.parse_args()
    
    scraped_dir = args.scraped_dir
    output_dir = args.output_dir
    
    if not scraped_dir.exists():
        print(f"❌ Scraped directory not found: {scraped_dir}")
        return
    
    print("🚀 Starting batch file combination")
    print("=" * 60)
    print(f"📁 Scraped directory: {scraped_dir}")
    print(f"📁 Output directory: {output_dir}")
    
    # Find all retailer directories
    if args.retailer:
        retailer_dirs = [scraped_dir / args.retailer]
        if not retailer_dirs[0].exists():
            print(f"\n❌ Retailer directory not found: {args.retailer}")
            return
    else:
        retailer_dirs = [d for d in scraped_dir.iterdir() if d.is_dir()]
    
    if not retailer_dirs:
        print("\n⚠️  No retailer directories found")
        return
    
    print(f"📦 Found {len(retailer_dirs)} retailer(s)")
    
    # Process each retailer
    success_count = 0
    for retailer_dir in sorted(retailer_dirs):
        retailer = retailer_dir.name
        if combine_retailer_batches(retailer, scraped_dir, output_dir):
            success_count += 1
    
    # Summary
    print("\n" + "=" * 60)
    print(f"✅ Successfully combined {success_count}/{len(retailer_dirs)} retailer(s)")
    print(f"📁 Output directory: {output_dir}")


if __name__ == '__main__':
    main()
