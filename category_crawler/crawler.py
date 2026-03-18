#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Category Crawler - Discover product URLs from e-commerce category pages.

This script crawls category pages from supported retailers and extracts
all product URLs, outputting them to a text file for use with the
existing product scraper (adw_ecommerce_product_scraper.py).

Usage:
    # Crawl all Thai Watsadu categories
    uv run python category_crawler/crawler.py --retailer thaiwatsadu

    # Crawl specific categories by ID
    uv run python category_crawler/crawler.py --retailer thaiwatsadu --categories 510100 510200

    # Limit pages per category
    uv run python category_crawler/crawler.py --retailer thaiwatsadu --max-pages 5

    # Custom output file
    uv run python category_crawler/crawler.py --retailer thaiwatsadu --output my_urls.txt
"""

import argparse
import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Set, Optional

# Fix Windows console encoding
if sys.platform == 'win32':
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from crawl4ai import AsyncWebCrawler
    CRAWL4AI_AVAILABLE = True
except ImportError:
    CRAWL4AI_AVAILABLE = False
    AsyncWebCrawler = None

from handlers import (
    ThaiWatsaduHandler,
    GlobalHouseHandler,
    HomeProHandler,
    DoHomeHandler,
    BoonthavornHandler,
    MegaHomeHandler,
    HardwareWarehouseHandler,
    MakroHandler,
    load_categories_universal,
    load_makro_categories,
    CrawlProgress,
)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


SUPPORTED_RETAILERS = {
    'thaiwatsadu': {
        'handler': ThaiWatsaduHandler,
        'categories_file': 'data/thaiwatsadu_complete_categories.json',
        'name': 'Thai Watsadu'
    },
    'globalhouse': {
        'handler': GlobalHouseHandler,
        'categories_file': 'data/globalhouse_complete_categories.json',
        'name': 'Global House'
    },
    'homepro': {
        'handler': HomeProHandler,
        'categories_file': 'data/homepro_complete_categories.json',
        'name': 'HomePro'
    },
    'dohome': {
        'handler': DoHomeHandler,
        'categories_file': 'data/dohome_complete_categories.json',
        'name': 'DoHome'
    },
    'boonthavorn': {
        'handler': BoonthavornHandler,
        'categories_file': 'data/boonthavorn_complete_categories.json',
        'name': 'Boonthavorn'
    },
    'megahome': {
        'handler': MegaHomeHandler,
        'categories_file': 'data/megahome_complete_categories.json',
        'name': 'MegaHome'
    },
    'hardwarehouse': {
        'handler': HardwareWarehouseHandler,
        'categories_file': 'data/hardwarehouse_complete_categories.json',
        'name': 'HardwareWarehouse'
    },
    'makro': {
        'handler': MakroHandler,
        'categories_file': 'data/makro_complete_categories.json',
        'name': 'Makro Pro',
        'loader': load_makro_categories,
    },
}


async def crawl_retailer(
    retailer: str,
    category_ids: Optional[List[str]] = None,
    max_pages: int = 10000,
    max_categories: Optional[int] = None,
    output_file: Optional[str] = None,
    delay: float = 1.0,
    resume: bool = False
) -> List[str]:
    """Crawl all categories for a retailer and extract product URLs.

    Args:
        retailer: Retailer identifier (e.g., 'thaiwatsadu')
        category_ids: Optional list of specific category IDs to crawl
        max_pages: Maximum pages to crawl per category
        max_categories: Maximum number of categories to process
        output_file: Path to output file for URLs
        delay: Delay between page requests in seconds

    Returns:
        List of all discovered product URLs
    """
    if not CRAWL4AI_AVAILABLE:
        logger.error("crawl4ai is not installed. Install with: pip install crawl4ai")
        return []

    if retailer not in SUPPORTED_RETAILERS:
        logger.error(f"Unsupported retailer: {retailer}")
        logger.info(f"Supported retailers: {', '.join(SUPPORTED_RETAILERS.keys())}")
        return []

    retailer_config = SUPPORTED_RETAILERS[retailer]
    logger.info(f"Starting crawl for {retailer_config['name']}")

    # Load categories using universal loader
    project_root = Path(__file__).parent.parent
    categories_path = project_root / retailer_config['categories_file']

    if not categories_path.exists():
        logger.error(f"Categories file not found: {categories_path}")
        return []

    loader = retailer_config.get('loader', load_categories_universal)
    categories = loader(str(categories_path))
    logger.info(f"Loaded {len(categories)} leaf categories from {categories_path.name}")

    # Filter categories if specific IDs provided
    if category_ids:
        # Convert to strings for comparison (IDs can be int or string)
        category_ids_str = [str(cid) for cid in category_ids]
        categories = [c for c in categories if str(c.category_id) in category_ids_str]
        logger.info(f"Filtered to {len(categories)} categories matching provided IDs")

    # Limit categories if specified
    if max_categories and len(categories) > max_categories:
        categories = categories[:max_categories]
        logger.info(f"Limited to first {max_categories} categories")

    if not categories:
        logger.error("No categories to process")
        return []

    # Generate output directory for this retailer
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_dir = Path(__file__).parent / 'outputs' / retailer / timestamp
    output_dir.mkdir(parents=True, exist_ok=True)

    # Also create a combined output file
    combined_file = output_dir / f"_all_urls.txt"

    # Initialize crawler
    all_urls: Set[str] = set()
    progress = CrawlProgress(total_categories=len(categories))

    # Clear combined file at start
    with open(combined_file, 'w', encoding='utf-8') as f:
        f.write('')

    logger.info(f"Output directory: {output_dir}")
    logger.info(f"Each category will be saved to a separate file")

    # Configure crawler with minimal cache to prevent disk space issues
    # For HomePro, add extra anti-detection measures
    browser_config = {
        "headless": True,
        "verbose": False,
        "browser_type": "chromium",
        "user_data_dir": None,  # Don't persist user data
        "use_managed_browser": True,
        "ignore_https_errors": True,
    }

    # For HomePro and HardwareWarehouse, use more frequent browser restarts to avoid detection
    browser_restart_interval = 5 if retailer in ['homepro', 'hardwarehouse'] else 10
    
    async with AsyncWebCrawler(**browser_config) as crawler:
        # Create handler
        handler_class = retailer_config['handler']

        # Define browser restart callback for long-running categories
        async def restart_browser_callback():
            """Restart browser to avoid detection during long category crawls."""
            nonlocal crawler, handler
            logger.info(f"  🔄 Restarting browser mid-category (anti-detection)...")
            await crawler.close()
            import gc
            gc.collect()
            wait_time = 5 if retailer in ['homepro', 'hardwarehouse'] else 2
            await asyncio.sleep(wait_time)
            # Recreate crawler with fresh context
            crawler = AsyncWebCrawler(**browser_config)
            await crawler.__aenter__()
            handler = handler_class(
                crawler=crawler,
                config={
                    'max_pages': max_pages,
                    'delay_between_pages': delay,
                    'restart_browser_callback': restart_browser_callback,
                }
            )
            logger.info(f"  ✓ Browser restarted with fresh session")
            return handler

        handler = handler_class(
            crawler=crawler,
            config={
                'max_pages': max_pages,
                'delay_between_pages': delay,
                'restart_browser_callback': restart_browser_callback,
            }
        )

        # Process each category
        for i, category in enumerate(categories, 1):
            logger.info(f"\n[{i}/{len(categories)}] Processing: {category.category_name}")
            logger.info(f"  Path: {category.path}")
            logger.info(f"  URL: {category.category_url}")
            
            # Prepare category file for incremental saves
            safe_name = str(category.category_id).replace('/', '_').replace('\\', '_')
            safe_name = ''.join(c if c.isalnum() or c in '-_' else '_' for c in safe_name)
            category_file = output_dir / f"{safe_name}.txt"
            
            # Define callback for incremental saves during crawl
            async def save_progress(urls_batch):
                """Save progress incrementally during large category crawls."""
                with open(category_file, 'w', encoding='utf-8') as f:
                    for url in sorted(urls_batch):
                        f.write(url + '\n')
                logger.debug(f"  💾 Saved {len(urls_batch)} URLs to checkpoint")
            
            # Attach callback to category object
            category._save_callback = save_progress

            try:
                urls = await handler.crawl_category(category, existing_urls=all_urls)
                new_count = len(urls)

                # Final save to individual category file
                if urls:
                    with open(category_file, 'w', encoding='utf-8') as f:
                        for url in sorted(urls):
                            f.write(url + '\n')

                    # Also append to combined file
                    with open(combined_file, 'a', encoding='utf-8') as f:
                        for url in sorted(urls):
                            f.write(url + '\n')

                    logger.info(f"  Saved {new_count} URLs to {category_file.name}")

                all_urls.update(urls)
                progress.processed_categories += 1
                progress.total_products_found = len(all_urls)

                logger.info(f"  Found {new_count} new products (Total: {len(all_urls)})")

                # Restart browser periodically to prevent detection and memory buildup
                # More frequent for HomePro (every 5 categories) vs others (every 10)
                if i % browser_restart_interval == 0 and i < len(categories):
                    logger.info(f"  🔄 Restarting browser after {i} categories (anti-detection + memory management)...")
                    await crawler.close()
                    import gc
                    gc.collect()
                    # Longer delay for HomePro to look less bot-like
                    wait_time = 5 if retailer == 'homepro' else 2
                    await asyncio.sleep(wait_time)
                    # Recreate crawler with fresh context
                    crawler = AsyncWebCrawler(**browser_config)
                    await crawler.__aenter__()
                    handler = handler_class(
                        crawler=crawler,
                        config={
                            'max_pages': max_pages,
                            'delay_between_pages': delay
                        }
                    )
                    logger.info(f"  ✓ Browser restarted with fresh session")


            except Exception as e:
                logger.error(f"  Error processing category: {e}")
                progress.failed_categories.append(category.category_name)

            # Small delay between categories (longer for HomePro and HardwareWarehouse to avoid rate limiting)
            category_delay = 2.0 if retailer in ['homepro', 'hardwarehouse'] else 0.5
            await asyncio.sleep(category_delay)

    # Convert to sorted list for return value
    url_list = sorted(all_urls)

    logger.info(f"\n{'='*60}")
    logger.info("CRAWL COMPLETE")
    logger.info(f"{'='*60}")
    logger.info(f"Total categories processed: {progress.processed_categories}/{progress.total_categories}")
    logger.info(f"Failed categories: {len(progress.failed_categories)}")
    logger.info(f"Total unique products found: {len(url_list)}")
    logger.info(f"Output directory: {output_dir}")
    logger.info(f"Combined file: {combined_file}")

    if progress.failed_categories:
        logger.warning(f"Failed categories: {', '.join(progress.failed_categories)}")

    return url_list


def main():
    """Main entry point for CLI."""
    parser = argparse.ArgumentParser(
        description='Crawl e-commerce category pages to discover product URLs',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Crawl all Thai Watsadu categories
  python crawler.py --retailer thaiwatsadu

  # Crawl specific categories
  python crawler.py --retailer thaiwatsadu --categories 510100 510200

  # Quick test with limited scope
  python crawler.py --retailer thaiwatsadu --max-categories 3 --max-pages 2

  # Custom output
  python crawler.py --retailer thaiwatsadu --output urls.txt
        """
    )

    parser.add_argument(
        '--retailer', '-r',
        required=True,
        choices=sorted(SUPPORTED_RETAILERS.keys()),
        help='Retailer to crawl'
    )

    parser.add_argument(
        '--categories', '-c',
        type=str,
        nargs='+',
        help='Specific category IDs to crawl (optional, can be numeric or string like APP0106)'
    )

    parser.add_argument(
        '--max-pages', '-p',
        type=int,
        default=100,
        help='Maximum pages to crawl per category (default: 100)'
    )

    parser.add_argument(
        '--max-categories', '-m',
        type=int,
        help='Maximum number of categories to process (for testing)'
    )

    parser.add_argument(
        '--output', '-o',
        type=str,
        help='Output file path (default: outputs/{retailer}_urls_{timestamp}.txt)'
    )

    parser.add_argument(
        '--delay', '-d',
        type=float,
        default=1.0,
        help='Delay between page requests in seconds (default: 1.0)'
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging'
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Run crawler
    urls = asyncio.run(crawl_retailer(
        retailer=args.retailer,
        category_ids=args.categories,
        max_pages=args.max_pages,
        max_categories=args.max_categories,
        output_file=args.output,
        delay=args.delay
    ))

    if urls:
        print(f"\nSuccessfully discovered {len(urls)} product URLs")
        print(f"You can now use the product scraper:")
        print(f"  uv run python adws/adw_ecommerce_product_scraper.py --input <output_file>")
    else:
        print("\nNo URLs discovered. Check logs for errors.")
        sys.exit(1)


if __name__ == '__main__':
    main()
