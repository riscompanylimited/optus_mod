#!/usr/bin/env python3
"""
Run product scraper on multiple batch files sequentially.

This script processes URL batch files one at a time, waiting for each to complete
before starting the next. Useful for processing large numbers of URLs without crashes.

Usage:
    python run_batches.py hp_part*.txt
    python run_batches.py --pattern "hp_part*.txt"
    python run_batches.py --pattern "*.txt" --max-concurrent 5 --delay 2.0
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime
import glob


def run_scraper(url_file: str, output_dir: str = "./results", max_concurrent: int = 3, delay: float = 1.0) -> tuple[bool, float]:
    """
    Run the scraper on a single URL file.
    
    Args:
        url_file: Path to URL file
        output_dir: Output directory for results
        max_concurrent: Maximum concurrent requests
        delay: Delay between requests
        
    Returns:
        Tuple of (success, duration_seconds)
    """
    # Generate output filename based on input filename
    input_path = Path(url_file)
    output_filename = f"{input_path.stem}.json"
    output_file = f"{output_dir}/{output_filename}"
    
    cmd = [
        "python",
        "adws/adw_ecommerce_product_scraper.py",
        "--urls-file", url_file,
        "--output-file", output_file,
        "--max-concurrent", str(max_concurrent),
        "--delay", str(delay)
    ]
    
    print(f"\n{'='*80}")
    print(f"🚀 Starting: {url_file}")
    print(f"📄 Output: {output_file}")
    print(f"{'='*80}")
    print(f"Command: {' '.join(cmd)}")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    start_time = time.time()
    
    try:
        result = subprocess.run(
            cmd,
            check=True,
            capture_output=False,
            text=True
        )
        
        duration = time.time() - start_time
        
        print()
        print(f"✅ Completed: {url_file}")
        print(f"📄 Saved to: {output_file}")
        print(f"⏱️  Duration: {duration:.1f} seconds ({duration/60:.1f} minutes)")
        print(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        return True, duration
        
    except subprocess.CalledProcessError as e:
        duration = time.time() - start_time
        
        print()
        print(f"❌ Failed: {url_file}")
        print(f"Error code: {e.returncode}")
        print(f"⏱️  Duration: {duration:.1f} seconds")
        
        return False, duration
    except KeyboardInterrupt:
        print("\n\n⚠️  Process interrupted by user (Ctrl+C)")
        raise
    except Exception as e:
        duration = time.time() - start_time
        
        print()
        print(f"❌ Error processing {url_file}: {e}")
        print(f"⏱️  Duration: {duration:.1f} seconds")
        
        return False, duration


def main():
    parser = argparse.ArgumentParser(
        description='Run product scraper on multiple batch files sequentially',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process all hp_part files
  python run_batches.py --pattern "hp_part*.txt"
  
  # Process with custom settings
  python run_batches.py --pattern "hp_part*.txt" --max-concurrent 5 --delay 2.0
  
  # Continue on errors
  python run_batches.py --pattern "*.txt" --continue-on-error
        """
    )
    
    parser.add_argument(
        'files',
        nargs='*',
        help='URL batch files to process'
    )
    
    parser.add_argument(
        '--pattern',
        help='Glob pattern to match files (e.g., "hp_part*.txt")'
    )
    
    parser.add_argument(
        '--max-concurrent',
        type=int,
        default=3,
        help='Maximum concurrent requests for scraper (default: 3)'
    )
    
    parser.add_argument(
        '--delay',
        type=float,
        default=1.0,
        help='Delay between requests in seconds (default: 1.0)'
    )
    
    parser.add_argument(
        '--continue-on-error',
        action='store_true',
        help='Continue processing even if a batch fails'
    )
    
    parser.add_argument(
        '--sleep-between',
        type=int,
        default=5,
        help='Sleep seconds between batches (default: 5)'
    )
    
    parser.add_argument(
        '--output-dir',
        default='./results',
        help='Output directory for result files (default: ./results)'
    )
    
    args = parser.parse_args()
    
    # Get list of files
    if args.pattern:
        files = sorted(glob.glob(args.pattern))
    elif args.files:
        files = args.files
    else:
        print("Error: Must specify files or --pattern")
        sys.exit(1)
    
    if not files:
        print(f"Error: No files found matching pattern")
        sys.exit(1)
    
    # Filter to only existing files
    existing_files = [f for f in files if Path(f).exists()]
    
    if not existing_files:
        print("Error: No existing files found")
        sys.exit(1)
    
    # Create output directory
    Path(args.output_dir).mkdir(parents=True, exist_ok=True)
    
    print("="*80)
    print("🎯 BATCH PROCESSING STARTED")
    print("="*80)
    print(f"Total batches: {len(existing_files)}")
    print(f"Output directory: {args.output_dir}")
    print(f"Max concurrent: {args.max_concurrent}")
    print(f"Delay: {args.delay}s")
    print(f"Sleep between batches: {args.sleep_between}s")
    print(f"Continue on error: {args.continue_on_error}")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    print("Files to process:")
    for i, f in enumerate(existing_files, 1):
        print(f"  {i}. {f}")
    print()
    
    # Process each file
    results = []
    total_start = time.time()
    
    try:
        for i, file in enumerate(existing_files, 1):
            print(f"\n📦 Processing batch {i}/{len(existing_files)}")
            
            success, duration = run_scraper(
                file,
                max_concurrent=args.max_concurrent,
                delay=args.delay
            )
            
            results.append({
                'file': file,
                'success': success,
                'duration': duration
            })
            
            if not success and not args.continue_on_error:
                print(f"\n⚠️  Stopping due to error in {file}")
                print("Use --continue-on-error to continue processing on errors")
                break
            
            # Sleep between batches (except after the last one)
            if i < len(existing_files):
                print(f"\n💤 Sleeping {args.sleep_between} seconds before next batch...")
                time.sleep(args.sleep_between)
    
    except KeyboardInterrupt:
        print("\n\n⚠️  Batch processing interrupted by user")
    
    # Print summary
    total_duration = time.time() - total_start
    successful = sum(1 for r in results if r['success'])
    failed = len(results) - successful
    
    print("\n")
    print("="*80)
    print("📊 BATCH PROCESSING SUMMARY")
    print("="*80)
    print(f"Total batches: {len(existing_files)}")
    print(f"Processed: {len(results)}")
    print(f"✅ Successful: {successful}")
    print(f"❌ Failed: {failed}")
    print(f"⏱️  Total time: {total_duration:.1f} seconds ({total_duration/60:.1f} minutes)")
    print(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    if results:
        print("Results by batch:")
        for i, result in enumerate(results, 1):
            status = "✅" if result['success'] else "❌"
            print(f"  {i}. {status} {result['file']} - {result['duration']:.1f}s")
    
    if failed > 0:
        print()
        print("⚠️  Some batches failed. Check logs above for details.")
        sys.exit(1)
    else:
        print()
        print("🎉 All batches completed successfully!")


if __name__ == '__main__':
    main()
