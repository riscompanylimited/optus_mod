#!/usr/bin/env python3
"""
Combine all _all_urls.txt files for each retailer into a single deduplicated file.
"""
import argparse
from pathlib import Path
from collections import defaultdict


DOMAIN_TO_RETAILER = {
    'homepro.co.th': 'homepro',
    'dohome.co.th': 'dohome',
    'boonthavorn.com': 'boonthavorn',
    'globalhouse.co.th': 'globalhouse',
    'megahome.co.th': 'megahome',
    'hardwarehouse.co.th': 'hardwarehouse',
    'thaiwatsadu.com': 'thaiwatsadu',
    'makro.pro': 'makro',
}


def detect_retailer_from_url(url: str) -> str:
    """Detect retailer name from URL domain."""
    url_lower = url.lower()
    for domain, name in DOMAIN_TO_RETAILER.items():
        if domain in url_lower:
            return name
    return None


def combine_retailer_urls(outputs_dir: Path, output_dir: Path = None, verbose: bool = True, retailer: str = None,
                          missing_urls_dir: Path = None):
    """
    Combine all _all_urls.txt files for each retailer.

    Args:
        outputs_dir: Path to category_crawler/outputs directory
        output_dir: Directory to save combined files (default: combined_urls/)
        verbose: Print progress information
        retailer: Optional specific retailer to process (e.g., 'hardwarehouse')
        missing_urls_dir: Optional directory containing missing URL txt files to merge in
    """
    if not outputs_dir.exists():
        print(f"Error: Directory not found: {outputs_dir}")
        return

    if output_dir is None:
        output_dir = Path('combined_urls')
    output_dir.mkdir(parents=True, exist_ok=True)

    # Dictionary to store URLs per retailer
    retailer_urls = defaultdict(set)

    # Scan each retailer folder
    for retailer_dir in sorted(outputs_dir.iterdir()):
        if not retailer_dir.is_dir():
            continue

        retailer_name = retailer_dir.name

        # Skip if specific retailer requested and this isn't it
        if retailer and retailer_name != retailer:
            continue
        if verbose:
            print(f"\n📁 Processing retailer: {retailer_name}")
        
        # Find all _all_urls.txt files in this retailer's subdirectories
        url_files = list(retailer_dir.glob("**/*_all_urls.txt"))
        
        if not url_files:
            if verbose:
                print(f"   ⚠️  No _all_urls.txt files found")
            continue
        
        if verbose:
            print(f"   Found {len(url_files)} _all_urls.txt file(s)")
        
        # Read all URLs from all files
        for url_file in url_files:
            try:
                with open(url_file, 'r', encoding='utf-8') as f:
                    urls = [line.strip() for line in f if line.strip()]
                    retailer_urls[retailer_name].update(urls)
                    if verbose:
                        print(f"   📄 {url_file.relative_to(outputs_dir)}: {len(urls)} URLs")
            except Exception as e:
                print(f"   ❌ Error reading {url_file}: {e}")
        
        # Save combined URLs to file
        if retailer_urls[retailer_name]:
            output_file = output_dir / f"{retailer_name}_all_urls.txt"
            sorted_urls = sorted(retailer_urls[retailer_name])
            
            try:
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write('\n'.join(sorted_urls) + '\n')
                
                if verbose:
                    print(f"   ✅ Combined to: {output_file}")
                    print(f"   📊 Total unique URLs: {len(sorted_urls)}")
            except Exception as e:
                print(f"   ❌ Error writing {output_file}: {e}")
    
    # Load missing URLs from missing_urls_dir (e.g. missing_url/)
    if missing_urls_dir is None:
        missing_urls_dir = Path('missing_url')
    if missing_urls_dir.exists():
        missing_files = list(missing_urls_dir.glob("*.txt"))
        if missing_files:
            if verbose:
                print(f"\n📁 Loading missing URLs from: {missing_urls_dir}")
            missing_count = 0
            for mf in sorted(missing_files):
                try:
                    with open(mf, 'r', encoding='utf-8') as f:
                        for line in f:
                            url = line.strip()
                            if not url or url.startswith('#'):
                                continue
                            detected = detect_retailer_from_url(url)
                            if detected is None:
                                continue
                            if retailer and detected != retailer:
                                continue
                            retailer_urls[detected].add(url)
                            missing_count += 1
                    if verbose:
                        print(f"   📄 {mf.name}: loaded")
                except Exception as e:
                    print(f"   ❌ Error reading {mf}: {e}")
            if verbose:
                print(f"   ✅ Added {missing_count} missing URLs across retailers")

    # Summary
    if verbose:
        print(f"\n{'='*60}")
        print("📊 Summary:")
        print(f"{'='*60}")
        for retailer_name in sorted(retailer_urls.keys()):
            count = len(retailer_urls[retailer_name])
            print(f"  {retailer_name:20s}: {count:6,d} unique URLs")
        print(f"{'='*60}")
        print(f"Total retailers processed: {len(retailer_urls)}")
        print(f"Output directory: {output_dir.absolute()}")


def main():
    parser = argparse.ArgumentParser(
        description="Combine all _all_urls.txt files for each retailer into a single deduplicated file"
    )
    parser.add_argument(
        '--outputs-dir',
        type=Path,
        default=Path('category_crawler/outputs'),
        help='Path to category_crawler/outputs directory (default: category_crawler/outputs)'
    )
    parser.add_argument(
        '--output-dir',
        type=Path,
        default=None,
        help='Directory to save combined files (default: combined_urls/)'
    )
    parser.add_argument(
        '--retailer',
        type=str,
        default=None,
        help='Process only specific retailer (e.g., hardwarehouse, homepro, etc.)'
    )
    parser.add_argument(
        '--missing-urls-dir',
        type=Path,
        default=None,
        help='Directory containing missing URL txt files to merge in (default: missing_url/)'
    )
    parser.add_argument(
        '--quiet',
        action='store_true',
        help='Suppress progress output'
    )

    args = parser.parse_args()

    combine_retailer_urls(
        outputs_dir=args.outputs_dir,
        output_dir=args.output_dir,
        verbose=not args.quiet,
        retailer=args.retailer,
        missing_urls_dir=args.missing_urls_dir,
    )


if __name__ == '__main__':
    main()
