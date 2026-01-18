#!/usr/bin/env python3
"""
Combine all JSON files in a folder into a single deduplicated JSON file.
"""
import argparse
import json
from pathlib import Path
from collections import defaultdict


def combine_json_files(input_dir: Path, output_dir: Path = None, verbose: bool = True):
    """
    Combine all JSON files in a directory, saving one file per retailer.
    
    Args:
        input_dir: Directory containing JSON files to combine
        output_dir: Output directory path (default: combined_json/)
        verbose: Print progress information
    """
    if not input_dir.exists():
        print(f"Error: Directory not found: {input_dir}")
        return
    
    if output_dir is None:
        output_dir = Path('combined_json')
    
    # Create output directory
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Find all JSON files
    json_files = sorted(input_dir.glob('*.json'))
    
    if not json_files:
        print(f"No JSON files found in {input_dir}")
        return
    
    if verbose:
        print(f"📁 Input directory: {input_dir}")
        print(f"📄 Found {len(json_files)} JSON file(s)\n")
    
    # Combined data structure: retailer -> list of products
    combined_data = defaultdict(list)
    total_products = 0
    
    # Process each JSON file
    for json_file in json_files:
        if verbose:
            print(f"📄 Processing: {json_file.name}")
        
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Handle different JSON structures
            if isinstance(data, dict):
                # Structure: {retailer_name: [products...], ...}
                for retailer, products in data.items():
                    if isinstance(products, list):
                        combined_data[retailer].extend(products)
                        if verbose:
                            print(f"   └─ {retailer}: {len(products)} products")
                        total_products += len(products)
                    else:
                        print(f"   ⚠️  Unexpected structure for retailer '{retailer}'")
            
            elif isinstance(data, list):
                # Structure: [products...]
                # Try to infer retailer from filename or use 'unknown'
                retailer = json_file.stem.split('_')[0] if '_' in json_file.stem else 'unknown'
                combined_data[retailer].extend(data)
                if verbose:
                    print(f"   └─ {retailer}: {len(data)} products")
                total_products += len(data)
            
            else:
                print(f"   ⚠️  Unexpected JSON structure in {json_file.name}")
        
        except json.JSONDecodeError as e:
            print(f"   ❌ JSON decode error in {json_file.name}: {e}")
        except Exception as e:
            print(f"   ❌ Error reading {json_file.name}: {e}")
    
    if not combined_data:
        print("\n❌ No data to combine!")
        return
    
    # Deduplicate products within each retailer (by URL if available)
    if verbose:
        print(f"\n🔄 Deduplicating products...")
    
    deduplicated_data = {}
    total_unique = 0
    
    for retailer, products in combined_data.items():
        seen = set()
        unique_products = []
        
        for product in products:
            # Use URL as unique identifier if available, otherwise use title
            identifier = product.get('url') or product.get('product_url') or product.get('title') or str(product)
            
            if identifier not in seen:
                seen.add(identifier)
                unique_products.append(product)
        
        deduplicated_data[retailer] = unique_products
        total_unique += len(unique_products)
        
        if verbose:
            duplicates = len(products) - len(unique_products)
            if duplicates > 0:
                print(f"   {retailer}: {len(products)} → {len(unique_products)} (removed {duplicates} duplicates)")
            else:
                print(f"   {retailer}: {len(unique_products)} unique products")
    
    # Save combined data - one file per retailer
    saved_files = []
    try:
        for retailer in sorted(deduplicated_data.keys()):
            products = deduplicated_data[retailer]
            
            # Create filename: combined_<retailer>_product.json
            output_file = output_dir / f"combined_{retailer}_product.json"
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(products, f, ensure_ascii=False, indent=2)
            
            saved_files.append((retailer, output_file, len(products)))
            
            if verbose:
                print(f"   ✅ {retailer}: {len(products):,} products → {output_file.name}")
        
        if verbose:
            print(f"\n{'='*60}")
            print("📊 Summary:")
            print(f"{'='*60}")
            print(f"Total files processed: {len(json_files)}")
            print(f"Total products (raw): {total_products:,}")
            print(f"Total unique products: {total_unique:,}")
            print(f"Duplicates removed: {total_products - total_unique:,}")
            print(f"\nOutput files created in: {output_dir.absolute()}")
            for retailer, file_path, count in saved_files:
                print(f"  {file_path.name:40s}: {count:6,d} products")
            print(f"{'='*60}")
    
    except Exception as e:
        print(f"\n❌ Error writing output files: {e}")


def main():
    parser = argparse.ArgumentParser(
        description="Combine all JSON files in a folder, creating one file per retailer in combined_json/ directory"
    )
    parser.add_argument(
        '--input-dir',
        type=Path,
        default=Path('waitforcom'),
        help='Directory containing JSON files to combine (default: waitforcom)'
    )
    parser.add_argument(
        '--output-dir',
        type=Path,
        default=None,
        help='Output directory path (default: combined_json/)'
    )
    parser.add_argument(
        '--quiet',
        action='store_true',
        help='Suppress progress output'
    )
    
    args = parser.parse_args()
    
    combine_json_files(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        verbose=not args.quiet
    )


if __name__ == '__main__':
    main()
