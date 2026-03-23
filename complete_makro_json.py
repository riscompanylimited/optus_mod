#!/usr/bin/env python3
"""
Complete makro.json with additional fields:
  - barcode: extracted from the URL (last segment after final '-')
  - category: looked up via category crawler output files

Usage:
    python complete_makro_json.py
    python complete_makro_json.py --input product_detail/makro.json --output product_detail/makro.json
"""

import sys
import platform

if platform.system() == 'Windows':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import argparse
import json
import os
from pathlib import Path


def flatten_categories(node: dict, result: dict):
    """Recursively flatten category tree into {category_id: category_name}."""
    result[node['category_id']] = node['category_name']
    for child in node.get('children', []):
        flatten_categories(child, result)


def load_category_map(categories_file: Path) -> dict:
    """Load {category_id: category_name} from makro_complete_categories.json."""
    with open(categories_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    result = {}
    for item in data:
        flatten_categories(item, result)
    return result


def load_url_to_category(crawl_dir: Path) -> dict:
    """
    Build {url: category_id} from all .txt files in the latest crawl directory.
    Each file is named {category_id}.txt and contains one URL per line.
    If a URL appears in multiple category files, the last one wins
    (files are processed in sorted order so deeper/more specific categories win).
    """
    url_to_cat = {}
    # Skip _all_urls.txt — it's just a summary of all URLs, not a real category
    txt_files = sorted(
        f for f in crawl_dir.glob('*.txt')
        if f.stem != '_all_urls'
    )
    print(f"   Loading {len(txt_files)} category files...", flush=True)
    for txt_file in txt_files:
        category_id = txt_file.stem
        with open(txt_file, 'r', encoding='utf-8') as f:
            for line in f:
                url = line.strip()
                if url:
                    url_to_cat[url] = category_id
    print(f"   Loaded {len(url_to_cat):,} URL→category mappings", flush=True)
    return url_to_cat


def get_latest_crawl_dir(crawl_base: Path) -> Path:
    """Return the most recent crawl directory (by name, which is timestamp-based)."""
    dirs = sorted([d for d in crawl_base.iterdir() if d.is_dir()])
    if not dirs:
        raise FileNotFoundError(f"No crawl directories found in {crawl_base}")
    return dirs[-1]


def extract_barcode(url: str) -> str | None:
    """
    Extract barcode from Makro URL.
    e.g. https://www.makro.pro/th/p/-0R6Jpu-389781411465304 -> '389781411465304'
    """
    if not url:
        return None
    # Last segment after the final '-'
    last_part = url.rstrip('/').split('/')[-1]  # e.g. '-0R6Jpu-389781411465304'
    idx = last_part.rfind('-')
    if idx == -1:
        return None
    barcode = last_part[idx + 1:]
    return barcode if barcode else None


def main():
    parser = argparse.ArgumentParser(
        description='Complete makro.json with barcode and category fields'
    )
    parser.add_argument(
        '--input',
        type=Path,
        default=Path('product_detail/makro.json'),
        help='Input makro JSON file (default: product_detail/makro.json)'
    )
    parser.add_argument(
        '--output',
        type=Path,
        default=None,
        help='Output file path (default: same as input, overwrites in place)'
    )
    parser.add_argument(
        '--categories-file',
        type=Path,
        default=Path('data/makro_complete_categories.json'),
        help='Makro categories JSON file (default: data/makro_complete_categories.json)'
    )
    parser.add_argument(
        '--crawl-dir',
        type=Path,
        default=Path('category_crawler/outputs/makro'),
        help='Base directory for makro category crawler outputs (default: category_crawler/outputs/makro)'
    )

    args = parser.parse_args()

    input_file = args.input
    output_file = args.output or args.input

    print('=' * 60, flush=True)
    print('🔧 Makro JSON Completer', flush=True)
    print('=' * 60, flush=True)
    print(f'📄 Input:  {input_file}', flush=True)
    print(f'💾 Output: {output_file}', flush=True)

    # Load products
    print(f'\n📦 Loading products from {input_file}...', flush=True)
    with open(input_file, 'r', encoding='utf-8') as f:
        products = json.load(f)
    print(f'   Loaded {len(products):,} products', flush=True)

    # Load category name map
    print(f'\n📂 Loading category names from {args.categories_file}...', flush=True)
    category_names = load_category_map(args.categories_file)
    print(f'   Loaded {len(category_names):,} categories', flush=True)

    # Load URL→category map from latest crawl
    print(f'\n🗂️  Loading URL→category mappings...', flush=True)
    latest_crawl = get_latest_crawl_dir(args.crawl_dir)
    print(f'   Using crawl: {latest_crawl.name}', flush=True)
    url_to_category_id = load_url_to_category(latest_crawl)

    # Process each product
    print(f'\n⚙️  Processing {len(products):,} products...', flush=True)
    barcode_count = 0
    category_count = 0
    missing_category = 0

    for product in products:
        url = product.get('url', '')

        # --- barcode ---
        barcode = extract_barcode(url)
        product['barcode'] = barcode
        if barcode:
            barcode_count += 1

        # --- category ---
        category_id = url_to_category_id.get(url)
        if category_id:
            category_name = category_names.get(category_id)
            product['category'] = category_name or category_id  # fallback to ID if name missing
            category_count += 1
        else:
            product['category'] = None
            missing_category += 1

    print(f'   ✅ Barcodes extracted: {barcode_count:,}/{len(products):,}', flush=True)
    print(f'   ✅ Categories matched: {category_count:,}/{len(products):,}', flush=True)
    if missing_category:
        print(f'   ⚠️  No category found:  {missing_category:,}/{len(products):,}', flush=True)

    # Save output
    print(f'\n💾 Saving to {output_file}...', flush=True)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(products, f, ensure_ascii=False, indent=2)

    print(f'✅ Done! Saved {len(products):,} products to {output_file}', flush=True)
    print('=' * 60, flush=True)


if __name__ == '__main__':
    main()
