#!/usr/bin/env python3
"""
Split URL file into smaller chunks for batch processing.

Usage:
    python split_urls.py hp_urls.txt --chunk-size 150 --prefix hp_part
"""

import argparse
from pathlib import Path


def split_urls(input_file: str, chunk_size: int = 150, prefix: str = "part", output_dir: str = None):
    """
    Split a URL file into multiple smaller files.
    
    Args:
        input_file: Path to input file containing URLs (one per line)
        chunk_size: Number of URLs per output file
        prefix: Prefix for output filenames
        output_dir: Directory to save output files (default: same as input)
    """
    input_path = Path(input_file)
    
    if not input_path.exists():
        print(f"Error: Input file '{input_file}' not found")
        return
    
    # Read all URLs
    with open(input_path, 'r', encoding='utf-8') as f:
        urls = [line.strip() for line in f if line.strip()]
    
    total_urls = len(urls)
    if total_urls == 0:
        print("Error: No URLs found in input file")
        return
    
    # Calculate number of files needed
    num_files = (total_urls + chunk_size - 1) // chunk_size
    
    print(f"Input file: {input_file}")
    print(f"Total URLs: {total_urls}")
    print(f"URLs per file: {chunk_size}")
    print(f"Files to create: {num_files}")
    print()
    
    # Determine output directory
    if output_dir:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
    else:
        output_path = input_path.parent
    
    # Split and save
    created_files = []
    for i in range(num_files):
        start_idx = i * chunk_size
        end_idx = min(start_idx + chunk_size, total_urls)
        chunk_urls = urls[start_idx:end_idx]
        
        # Create output filename
        output_filename = f"{prefix}{i+1}.txt"
        output_file = output_path / output_filename
        
        # Write chunk to file
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(chunk_urls) + '\n')
        
        created_files.append(output_filename)
        print(f"Created: {output_filename} ({len(chunk_urls)} URLs)")
    
    print()
    print(f"✅ Successfully split {total_urls} URLs into {num_files} files")
    print(f"📁 Output directory: {output_path}")
    
    # Print example commands
    print()
    print("Example scraping commands:")
    for filename in created_files[:3]:  # Show first 3 as examples
        print(f"  python adws/adw_ecommerce_product_scraper.py --urls-file {output_path / filename}")
    if len(created_files) > 3:
        print(f"  ... and {len(created_files) - 3} more files")


def main():
    parser = argparse.ArgumentParser(
        description='Split URL file into smaller chunks for batch processing',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Split hp_urls.txt into 150 URLs per file with prefix hp_part
  python split_urls.py hp_urls.txt --chunk-size 150 --prefix hp_part
  
  # Split into 200 URLs per file
  python split_urls.py urls.txt --chunk-size 200
  
  # Save to specific directory
  python split_urls.py urls.txt --chunk-size 150 --output-dir ./batches
        """
    )
    
    parser.add_argument(
        'input_file',
        help='Input file containing URLs (one per line)'
    )
    
    parser.add_argument(
        '--chunk-size',
        type=int,
        default=150,
        help='Number of URLs per output file (default: 150)'
    )
    
    parser.add_argument(
        '--prefix',
        default='part',
        help='Prefix for output filenames (default: part)'
    )
    
    parser.add_argument(
        '--output-dir',
        help='Output directory for split files (default: same as input file)'
    )
    
    args = parser.parse_args()
    
    split_urls(
        args.input_file,
        chunk_size=args.chunk_size,
        prefix=args.prefix,
        output_dir=args.output_dir
    )


if __name__ == '__main__':
    main()
