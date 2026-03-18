#!/usr/bin/env python3
"""
Automatically split all combined URL files into batches.
Reads from combined_urls/ folder and outputs to split_urls/<retailer>/ folders.
"""
import argparse
from pathlib import Path
import math


# ============================================================
# CONFIGURATION: Retailer-specific chunk sizes
# ============================================================
# Set custom chunk sizes for specific retailers
# Format: 'retailer_name': chunk_size
# If a retailer is not listed here, it will use the default chunk size (150)
RETAILER_CHUNK_SIZES = {
    'globalhouse': 150,
    'hardwarehouse': 50,
    'makro': 100,
    # 'homepro': 50,
    # 'boonthavorn': 100,
    # Add more retailers as needed
}
# ============================================================


def split_file(input_file: Path, output_dir: Path, chunk_size: int, prefix: str, verbose: bool = True):
    """Split a file into chunks, only adding new URLs not already in existing files."""
    # Read all URLs from input file
    with open(input_file, 'r', encoding='utf-8') as f:
        urls = [line.strip() for line in f if line.strip()]
    
    if not urls:
        if verbose:
            print(f"   ⚠️  No URLs found in {input_file.name}")
        return 0, 0
    
    # Create output directory
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Read existing URLs from all existing part files
    existing_urls = set()
    existing_files = sorted(output_dir.glob(f"{prefix}_*.txt"))
    start_part_number = 1
    
    if existing_files:
        for existing_file in existing_files:
            with open(existing_file, 'r', encoding='utf-8') as f:
                existing_urls.update(line.strip() for line in f if line.strip())
        
        # Get the last part number to continue from
        last_file = existing_files[-1]
        # Extract number from filename like "retailer_part_123.txt"
        import re
        match = re.search(r'_(\d+)\.txt$', last_file.name)
        if match:
            start_part_number = int(match.group(1)) + 1
        
        if verbose:
            print(f"   📂 Found {len(existing_files)} existing file(s) with {len(existing_urls):,} URLs")
    
    # Filter out URLs that already exist
    new_urls = [url for url in urls if url not in existing_urls]
    
    if not new_urls:
        if verbose:
            print(f"   ✅ No new URLs to add (all {len(urls):,} URLs already exist)")
        return 0, 0
    
    if verbose:
        print(f"   🆕 Found {len(new_urls):,} new URLs to add")
    
    # Calculate number of new chunks needed
    num_new_chunks = math.ceil(len(new_urls) / chunk_size)
    
    # Split new URLs into chunks
    for i in range(num_new_chunks):
        start_idx = i * chunk_size
        end_idx = min((i + 1) * chunk_size, len(new_urls))
        chunk_urls = new_urls[start_idx:end_idx]
        
        # Output filename: continue numbering from last file
        part_number = start_part_number + i
        output_file = output_dir / f"{prefix}_{part_number:03d}.txt"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(chunk_urls) + '\n')
        
        if verbose:
            print(f"   📄 {output_file.name}: {len(chunk_urls)} URLs (NEW)")
    
    return num_new_chunks, len(new_urls)


def split_all_urls(input_dir: Path, output_base_dir: Path, chunk_size: int = 150, retailer_chunk_sizes: dict = None, specific_retailer: str = None, verbose: bool = True):
    """
    Split all *_all_urls.txt files from combined_urls/ folder.
    
    Args:
        input_dir: Directory containing combined URL files (default: combined_urls/)
        output_base_dir: Base directory for split files (default: split_urls/)
        chunk_size: Number of URLs per chunk (default)
        retailer_chunk_sizes: Dict of retailer-specific chunk sizes (e.g., {'globalhouse': 30})
        specific_retailer: Only process this specific retailer (e.g., 'boonthavorn')
        verbose: Print progress information
    """
    if retailer_chunk_sizes is None:
        retailer_chunk_sizes = {}
    if not input_dir.exists():
        print(f"Error: Directory not found: {input_dir}")
        return
    
    # Find all *_all_urls.txt files
    url_files = sorted(input_dir.glob('*_all_urls.txt'))
    
    # Filter by specific retailer if provided
    if specific_retailer:
        url_files = [f for f in url_files if f.stem.replace('_all_urls', '') == specific_retailer]
        if not url_files:
            print(f"Error: No URL file found for retailer: {specific_retailer}")
            return
    
    if not url_files:
        print(f"No *_all_urls.txt files found in {input_dir}")
        return
    
    if verbose:
        print(f"📁 Input directory: {input_dir}")
        print(f"📁 Output directory: {output_base_dir}")
        print(f"📊 Chunk size: {chunk_size} URLs per file")
        print(f"📄 Found {len(url_files)} URL file(s)\n")
    
    total_files = 0
    total_urls = 0
    total_new_urls = 0
    
    # Process each URL file
    for url_file in url_files:
        # Extract retailer name from filename (e.g., "boonthavorn_all_urls.txt" -> "boonthavorn")
        retailer = url_file.stem.replace('_all_urls', '')
        
        # Use retailer-specific chunk size if available, otherwise use default
        retailer_chunk_size = retailer_chunk_sizes.get(retailer, chunk_size)
        
        if verbose:
            print(f"📦 Processing: {retailer}")
            if retailer in retailer_chunk_sizes:
                print(f"   🔧 Using custom chunk size: {retailer_chunk_size} URLs per file")
        
        # Output directory: split_urls/<retailer>/
        output_dir = output_base_dir / retailer
        
        # Prefix for split files: <retailer>_part
        prefix = f"{retailer}_part"
        
        # Count URLs
        with open(url_file, 'r', encoding='utf-8') as f:
            url_count = sum(1 for line in f if line.strip())
        
        if verbose:
            print(f"   📊 Total URLs in source: {url_count:,}")
        
        # Split the file (will deduplicate against existing)
        num_new_chunks, num_new_urls = split_file(url_file, output_dir, retailer_chunk_size, prefix, verbose)
        
        if num_new_chunks > 0 and verbose:
            print(f"   ✅ Created {num_new_chunks} new file(s) with {num_new_urls:,} URLs in {output_dir}\n")
        elif verbose:
            print()
        
        total_files += num_new_chunks
        total_urls += url_count
        total_new_urls += num_new_urls
    
    # Summary
    if verbose:
        print(f"{'='*60}")
        print("📊 Summary:")
        print(f"{'='*60}")
        print(f"Total retailers processed: {len(url_files)}")
        print(f"Total URLs in source files: {total_urls:,}")
        print(f"Total new URLs added: {total_new_urls:,}")
        print(f"Total new files created: {total_files}")
        print(f"Output directory: {output_base_dir.absolute()}")
        print(f"{'='*60}")


def main():
    parser = argparse.ArgumentParser(
        description="Split all combined URL files into batches organized by retailer"
    )
    parser.add_argument(
        '--input-dir',
        type=Path,
        default=Path('combined_urls'),
        help='Directory containing combined URL files (default: combined_urls/)'
    )
    parser.add_argument(
        '--output-dir',
        type=Path,
        default=Path('split_urls'),
        help='Base directory for split files (default: split_urls/)'
    )
    parser.add_argument(
        '--chunk-size',
        type=int,
        default=150,
        help='Number of URLs per chunk (default: 150)'
    )
    parser.add_argument(
        '--retailer-chunk-size',
        action='append',
        help='Custom chunk size for specific retailer (format: retailer:size, e.g., globalhouse:30). Can be used multiple times.'
    )
    parser.add_argument(
        '--quiet',
        action='store_true',
        help='Suppress progress output'
    )
    parser.add_argument(
        '--retailer',
        type=str,
        default=None,
        help='Only process this specific retailer (e.g., boonthavorn, homepro)'
    )
    
    args = parser.parse_args()
    
    # Parse retailer-specific chunk sizes from command line (overrides config)
    retailer_chunk_sizes = RETAILER_CHUNK_SIZES.copy()
    if args.retailer_chunk_size:
        for item in args.retailer_chunk_size:
            try:
                retailer, size = item.split(':')
                retailer_chunk_sizes[retailer.strip()] = int(size)
            except ValueError:
                print(f"Warning: Invalid format '{item}', expected 'retailer:size'. Skipping.")
    
    split_all_urls(
        input_dir=args.input_dir,
        output_base_dir=args.output_dir,
        chunk_size=args.chunk_size,
        retailer_chunk_sizes=retailer_chunk_sizes,
        specific_retailer=args.retailer,
        verbose=not args.quiet
    )


if __name__ == '__main__':
    main()
