#!/usr/bin/env python3
"""
Automatically scrape all split URL batches with smart deduplication.

This script:
1. Reads split URL files from split_urls/<retailer>/ directories
2. Loads existing JSON files from scraped_urls/<retailer>/ to identify already-scraped URLs
3. Creates temporary files with only unscraped URLs
4. Runs the scraper for each batch
5. Outputs results to scraped_urls/<retailer>/ directories
"""

import sys
import platform

# Fix Windows UTF-8 encoding issues
if platform.system() == 'Windows':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import argparse
import json
import subprocess
import time
import gc
from pathlib import Path
from typing import Set, List, Tuple


def load_scraped_urls(scraped_dir: Path) -> Set[str]:
    """Load all URLs that have already been scraped from JSON files."""
    scraped_urls = set()
    
    if not scraped_dir.exists():
        return scraped_urls
    
    # Find all JSON files in the directory (including subdirectories)
    json_files = list(scraped_dir.glob('**/*.json'))
    
    for json_file in json_files:
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
                # Handle different JSON structures
                if isinstance(data, list):
                    # Array of products
                    for product in data:
                        if isinstance(product, dict) and 'url' in product:
                            scraped_urls.add(product['url'])
                elif isinstance(data, dict):
                    # Could be wrapped in retailer key or have products array
                    for key, value in data.items():
                        if isinstance(value, list):
                            for product in value:
                                if isinstance(product, dict) and 'url' in product:
                                    scraped_urls.add(product['url'])
        except Exception as e:
            print(f"      ⚠️  Error reading {json_file.name}: {e}", flush=True)
    
    return scraped_urls


def filter_unscraped_urls(url_file: Path, scraped_urls: Set[str]) -> Tuple[List[str], int]:
    """Filter out URLs that have already been scraped."""
    with open(url_file, 'r', encoding='utf-8') as f:
        all_urls = [line.strip() for line in f if line.strip()]
    
    unscraped_urls = [url for url in all_urls if url not in scraped_urls]
    
    return unscraped_urls, len(all_urls)


def create_filtered_url_file(urls: List[str], output_file: Path):
    """Create a temporary file with filtered URLs."""
    # Ensure parent directory exists
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(urls))


def run_scraper(
    url_file: Path,
    output_dir: Path,
    retailer: str,
    batch_number: int,
    verbose: bool = True,
    homepro_proxy: str = None
) -> bool:
    """Run the scraper on a URL file."""
    
    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Get absolute paths
    abs_url_file = url_file.resolve()
    abs_scraper_path = (Path.cwd() / 'adws' / 'adw_ecommerce_product_scraper.py').resolve()
    
    # Final output filename
    final_output_file = output_dir / f"{retailer}_batch_{batch_number:03d}.json"
    
    # Use a dummy output file in the target directory
    # The scraper will save {retailer}.json in that directory regardless
    dummy_output = output_dir / "dummy.json"
    
    # Build command
    cmd = [
        'python',
        str(abs_scraper_path),
        '--urls-file', str(abs_url_file),
        '--output-file', str(dummy_output),
        '--no-incremental-save',  # Disable incremental save for better performance
    ]

    # Add retailer-specific settings
    if retailer == 'hardwarehouse':
        # HardwareWarehouse requires non-headless mode to bypass bot detection
        # Also needs fresh browser for each product (handled in scraper)
        cmd.extend(['--no-headless', '--max-concurrent', '2', '--delay', '1.0'])
    elif retailer == 'homepro':
        # Homepro needs lower concurrency to avoid browser crashes
        cmd.extend(['--max-concurrent', '3', '--delay', '2.0'])
        # Add proxy if provided (to bypass Cloudflare Turnstile)
        if homepro_proxy:
            cmd.extend(['--proxy', homepro_proxy])
    elif retailer == 'makro':
        # Makro uses Playwright to set postal code before scraping
        # Low concurrency to avoid browser resource exhaustion
        cmd.extend(['--max-concurrent', '3', '--delay', '1.0'])
    
    # Set environment variables for proper encoding and unbuffered output
    import os
    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONUNBUFFERED'] = '1'
    # Force Rich to use ANSI mode instead of legacy Win32 console
    # This prevents UnicodeEncodeError from crawl4ai's Unicode progress chars (↓ ✓ ◆ ●)
    env['TERM'] = 'xterm-256color'
    env['COLORTERM'] = 'truecolor'
    
    if verbose:
        print(f"      🔄 Scraping in progress...", flush=True)
        print(f"      📝 Output will be: {final_output_file.name}", flush=True)
    
    try:
        # Use Popen to monitor output and handle hanging after 100%
        import time
        import threading
        
        # Calculate maximum allowed time based on number of URLs in the file
        # Most batches complete in under 10 minutes, so give a reasonable timeout
        with open(abs_url_file, 'r', encoding='utf-8') as f:
            num_urls = sum(1 for line in f if line.strip())
        
        # Makro uses Playwright with postal code setup — much slower per URL
        if retailer == 'makro':
            max_time_per_url = 60  # seconds per URL (100 URLs × 60s = 100 min max)
        else:
            max_time_per_url = 8   # seconds per URL (150 URLs × 8s = 20 min max)
        max_total_time = max(600, max_time_per_url * num_urls)  # At least 10 min
        
        process = subprocess.Popen(
            cmd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace',
            bufsize=1
        )
        
        # Track start time for total timeout
        start_time = time.time()
        
        # Flag to track if we've seen 100% completion
        completed_100_percent = False
        completion_time = None
        
        # Monitor output in real-time
        for line in iter(process.stdout.readline, ''):
            if line:
                print(line, end='', flush=True)
                # Check if scraping reached 100%
                if '100%' in line and 'Scraping products' in line:
                    completed_100_percent = True
                    completion_time = time.time()
            
            # Check if we've exceeded total timeout
            elapsed = time.time() - start_time
            if elapsed > max_total_time:
                if verbose:
                    print(f"\n      ⚠️  Process exceeded maximum time ({max_total_time}s), terminating...", flush=True)
                process.terminate()
                time.sleep(2)
                if process.poll() is None:
                    process.kill()
                break
        
        # Close stdout
        process.stdout.close()
        
        # If we saw 100% completion, give it time to write JSON then force terminate
        # Makro needs longer cleanup time due to larger result sets and Playwright teardown
        cleanup_timeout = 120 if retailer == 'makro' else 30
        if completed_100_percent and completion_time:
            elapsed = time.time() - completion_time
            remaining = max(0, cleanup_timeout - elapsed)
            
            if remaining > 0:
                if verbose:
                    print(f"      ⏳ Waiting up to {int(remaining)}s for cleanup...", flush=True)
                try:
                    process.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    if verbose:
                        print(f"      ⚠️  Process hung after 100% - force terminating...", flush=True)
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
        else:
            # No 100% seen, wait with longer timeout (shouldn't happen for successful scrapes)
            try:
                process.wait(timeout=1800)
            except subprocess.TimeoutExpired:
                if verbose:
                    print(f"      ⚠️  Process timed out - terminating...", flush=True)
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        
        # Get return code
        returncode = process.returncode
        
        # Accept exit codes: 0 (full success), 2 (partial success), or negative (killed) if 100% complete
        if returncode in [0, 2] or (returncode is not None and returncode < 0 and completed_100_percent):
            # With --no-incremental-save, scraper saves to dummy.json
            # Rename it to include batch number
            retailer_file = dummy_output
            
            if retailer_file.exists():
                import shutil
                try:
                    shutil.move(str(retailer_file), str(final_output_file))
                    if verbose:
                        if returncode == 0:
                            print(f"      ✅ Scraping completed successfully (100%)", flush=True)
                        elif returncode == 2:
                            print(f"      ✅ Scraping completed with partial success (some URLs failed)", flush=True)
                        else:
                            print(f"      ✅ Scraping completed successfully", flush=True)
                        print(f"      💾 Saved to: {final_output_file.name}", flush=True)
                    return True
                except Exception as e:
                    if verbose:
                        print(f"      ❌ Failed to rename file: {e}", flush=True)
                    return False
            else:
                if verbose:
                    print(f"      ⚠️  Scraper completed but output file not found", flush=True)
                return False
        else:
            if verbose:
                print(f"      ❌ Scraping failed with exit code {returncode}", flush=True)
            return False
    
    except Exception as e:
        if verbose:
            print(f"      ❌ Error running scraper: {e}", flush=True)
        return False


def scrape_retailer_batches(
    retailer: str,
    split_dir: Path,
    scraped_dir: Path,
    temp_dir: Path,
    sleep_between: int = 10,
    continue_on_error: bool = True,
    verbose: bool = True,
    homepro_proxy: str = None
):
    """Scrape all batches for a retailer with smart deduplication."""
    
    if verbose:
        print(f"\n📦 Processing retailer: {retailer}", flush=True)
    
    # Find all part files for this retailer
    pattern = f"{retailer}_part_*.txt"
    part_files = sorted(split_dir.glob(pattern))
    
    if not part_files:
        if verbose:
            print(f"   ⚠️  No part files found matching {pattern}", flush=True)
        return
    
    if verbose:
        print(f"   📄 Found {len(part_files)} part file(s)", flush=True)
    
    # Load already scraped URLs
    scraped_urls = load_scraped_urls(scraped_dir)
    if verbose and scraped_urls:
        print(f"   📊 Found {len(scraped_urls):,} already scraped URLs", flush=True)
    
    # Find the next available batch number
    existing_batches = list(scraped_dir.glob(f"{retailer}_batch_*.json"))
    if existing_batches:
        batch_numbers = []
        for f in existing_batches:
            try:
                num = int(f.stem.split('_batch_')[1])
                batch_numbers.append(num)
            except:
                pass
        next_batch_num = max(batch_numbers) + 1 if batch_numbers else 1
    else:
        next_batch_num = 1
    
    if verbose and existing_batches:
        print(f"   📦 Found {len(existing_batches)} existing batch file(s), starting from batch {next_batch_num}", flush=True)
    
    # Process each part file
    total_processed = 0
    total_skipped = 0
    total_failed = 0
    batch_counter = next_batch_num
    
    for i, part_file in enumerate(part_files, 1):
        if verbose:
            print(f"\n   [{i}/{len(part_files)}] Processing: {part_file.name}", flush=True)
        
        # Filter out already scraped URLs
        unscraped_urls, total_urls = filter_unscraped_urls(part_file, scraped_urls)
        skipped_count = total_urls - len(unscraped_urls)
        
        if verbose:
            print(f"      📊 {total_urls} URLs total, {skipped_count} already scraped, {len(unscraped_urls)} to scrape", flush=True)
        
        if not unscraped_urls:
            if verbose:
                print(f"      ⏭️  Skipping - all URLs already scraped", flush=True)
            total_skipped += total_urls
            continue
        
        # Create temporary file with unscraped URLs
        temp_file = temp_dir / f"{retailer}_temp_{i:03d}.txt"
        create_filtered_url_file(unscraped_urls, temp_file)
        
        # Run scraper with incremental batch counter
        success = run_scraper(temp_file, scraped_dir, retailer, batch_counter, verbose, homepro_proxy=homepro_proxy)
        
        # Clean up temp file
        try:
            temp_file.unlink()
        except:
            pass
        
        if success:
            total_processed += len(unscraped_urls)
            total_skipped += skipped_count
            
            # Update scraped URLs set
            scraped_urls.update(unscraped_urls)
            
            # Increment batch counter for next batch
            batch_counter += 1
        else:
            total_failed += len(unscraped_urls)
            if not continue_on_error:
                if verbose:
                    print(f"\n   ❌ Stopping due to error (--continue-on-error not set)", flush=True)
                break
        
        # Sleep between batches (except after last batch)
        if i < len(part_files) and sleep_between > 0:
            if verbose:
                print(f"      😴 Sleeping {sleep_between}s before next batch...", flush=True)
            
            # Force garbage collection to free memory
            gc.collect()
            time.sleep(sleep_between)
    
    # Summary
    if verbose:
        print(f"\n   {'='*60}", flush=True)
        print(f"   📊 Retailer '{retailer}' Summary:", flush=True)
        print(f"   {'='*60}", flush=True)
        print(f"   Total URLs processed: {total_processed:,}", flush=True)
        print(f"   Total URLs skipped (already scraped): {total_skipped:,}", flush=True)
        if total_failed > 0:
            print(f"   Total URLs failed: {total_failed:,}", flush=True)
        print(f"   Output directory: {scraped_dir}", flush=True)
        print(f"   {'='*60}", flush=True)


def scrape_all_retailers(
    split_base_dir: Path,
    scraped_base_dir: Path,
    temp_dir: Path,
    sleep_between: int = 10,
    continue_on_error: bool = True,
    verbose: bool = True,
    specific_retailer: str = None,
    homepro_proxy: str = None
):
    """Scrape all retailers automatically."""
    
    if not split_base_dir.exists():
        print(f"Error: Split directory not found: {split_base_dir}", flush=True)
        return
    
    # Find all retailer directories
    retailer_dirs = [d for d in split_base_dir.iterdir() if d.is_dir()]
    
    # Filter by specific retailer if requested
    if specific_retailer:
        retailer_dirs = [d for d in retailer_dirs if d.name == specific_retailer]
        if not retailer_dirs:
            print(f"Retailer '{specific_retailer}' not found in {split_base_dir}", flush=True)
            return
    
    if not retailer_dirs:
        print(f"No retailer directories found in {split_base_dir}", flush=True)
        return
    
    if verbose:
        print(f"{'='*60}", flush=True)
        if specific_retailer:
            print(f"🚀 Starting batch scraping for retailer: {specific_retailer}", flush=True)
        else:
            print(f"🚀 Starting batch scraping for all retailers", flush=True)
        print(f"{'='*60}", flush=True)
        print(f"📁 Split URLs directory: {split_base_dir}", flush=True)
        print(f"📁 Output directory: {scraped_base_dir}", flush=True)
        print(f"📁 Temp directory: {temp_dir}", flush=True)
        print(f"⏱️  Sleep between batches: {sleep_between}s", flush=True)
        print(f"🔄 Continue on error: {continue_on_error}", flush=True)
        print(f"📦 Found {len(retailer_dirs)} retailer(s)", flush=True)
    
    # Create temp directory
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    # Process each retailer
    for retailer_dir in sorted(retailer_dirs):
        retailer = retailer_dir.name
        scraped_dir = scraped_base_dir / retailer
        
        scrape_retailer_batches(
            retailer=retailer,
            split_dir=retailer_dir,
            scraped_dir=scraped_dir,
            temp_dir=temp_dir,
            sleep_between=sleep_between,
            continue_on_error=continue_on_error,
            verbose=verbose,
            homepro_proxy=homepro_proxy
        )
    
    # Clean up temp directory
    try:
        for temp_file in temp_dir.glob('*'):
            temp_file.unlink()
        temp_dir.rmdir()
    except:
        pass
    
    if verbose:
        print(f"\n{'='*60}", flush=True)
        print(f"✅ All retailers processed!", flush=True)
        print(f"{'='*60}", flush=True)


def main():
    parser = argparse.ArgumentParser(
        description="Automatically scrape all split URL batches with smart deduplication"
    )
    parser.add_argument(
        '--split-dir',
        type=Path,
        default=Path('split_urls'),
        help='Base directory containing split URLs by retailer (default: split_urls/)'
    )
    parser.add_argument(
        '--output-dir',
        type=Path,
        default=Path('scraped_urls'),
        help='Base directory for scraped output by retailer (default: scraped_urls/)'
    )
    parser.add_argument(
        '--temp-dir',
        type=Path,
        default=Path('.temp_scrape'),
        help='Temporary directory for filtered URL files (default: .temp_scrape/)'
    )
    parser.add_argument(
        '--sleep-between',
        type=int,
        default=10,
        help='Seconds to sleep between batches (default: 10)'
    )
    parser.add_argument(
        '--continue-on-error',
        action='store_true',
        default=True,
        help='Continue processing even if a batch fails (default: True)'
    )
    parser.add_argument(
        '--stop-on-error',
        action='store_false',
        dest='continue_on_error',
        help='Stop processing if a batch fails'
    )
    parser.add_argument(
        '--quiet',
        action='store_true',
        help='Suppress verbose output'
    )
    parser.add_argument(
        '--retailer',
        type=str,
        default=None,
        help='Process only this specific retailer (e.g., globalhouse, homepro, makro)'
    )
    parser.add_argument(
        '--homepro-proxy',
        type=str,
        default=None,
        help='Proxy URL for HomePro only, to bypass Cloudflare (e.g. http://user:pass@host:port)'
    )

    args = parser.parse_args()

    scrape_all_retailers(
        split_base_dir=args.split_dir,
        scraped_base_dir=args.output_dir,
        temp_dir=args.temp_dir,
        sleep_between=args.sleep_between,
        continue_on_error=args.continue_on_error,
        verbose=not args.quiet,
        specific_retailer=args.retailer,
        homepro_proxy=args.homepro_proxy
    )


if __name__ == '__main__':
    main()
