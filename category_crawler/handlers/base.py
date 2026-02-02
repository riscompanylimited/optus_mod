"""
Base handler class for category crawling.

This module provides the abstract base class that all retailer-specific
handlers should inherit from.
"""

import asyncio
import re
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Set, Dict, Any
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class CategoryInfo:
    """Information about a category to crawl."""
    category_id: str  # Can be int or string (e.g., "APP0106" for HomePro)
    category_name: str
    category_url: str
    path: str = ""
    level: int = 1


@dataclass
class CrawlProgress:
    """Track crawling progress."""
    total_categories: int = 0
    processed_categories: int = 0
    total_products_found: int = 0
    failed_categories: List[str] = None

    def __post_init__(self):
        if self.failed_categories is None:
            self.failed_categories = []


class BaseCategoryHandler(ABC):
    """Abstract base class for category handlers.

    Each retailer should implement their own handler that inherits from this class,
    providing the specific logic for:
    - Extracting product URLs from category pages
    - Handling pagination
    - Detecting total products/pages
    """

    def __init__(self, crawler=None, config: Dict[str, Any] = None):
        """Initialize the handler.

        Args:
            crawler: AsyncWebCrawler instance to use for scraping
            config: Optional configuration dictionary
        """
        self.crawler = crawler
        self.config = config or {}
        self.products_per_page = self.config.get('products_per_page', 24)
        self.max_pages = self.config.get('max_pages', 10000)  # Safety limit (high limit for large catalogs)
        self.delay_between_pages = self.config.get('delay_between_pages', 1.0)
        self.restart_browser_callback = self.config.get('restart_browser_callback', None)
        self.pages_crawled_since_restart = 0  # Track pages for mid-category restarts

    @property
    @abstractmethod
    def retailer_name(self) -> str:
        """Return the retailer name."""
        pass

    @property
    @abstractmethod
    def base_domain(self) -> str:
        """Return the base domain for this retailer."""
        pass

    @abstractmethod
    async def extract_product_urls(self, html_content: str, page_url: str) -> List[str]:
        """Extract product URLs from a category page HTML.

        Args:
            html_content: The HTML content of the category page
            page_url: The URL of the current page

        Returns:
            List of product URLs found on the page
        """
        pass

    @abstractmethod
    async def get_total_products(self, html_content: str) -> int:
        """Get total number of products in a category.

        Args:
            html_content: The HTML content of the category page

        Returns:
            Total number of products, or 0 if unknown
        """
        pass

    @abstractmethod
    def get_page_url(self, base_url: str, page_number: int) -> str:
        """Get the URL for a specific page number.

        Args:
            base_url: The base category URL
            page_number: The page number (1-indexed)

        Returns:
            The URL for the specified page
        """
        pass

    async def crawl_category(self, category: CategoryInfo, existing_urls: Set[str] = None) -> List[str]:
        """Crawl all pages of a category and extract product URLs.

        Args:
            category: CategoryInfo object with category details
            existing_urls: Optional set of already-found URLs to skip duplicates

        Returns:
            List of unique product URLs found in the category
        """
        if existing_urls is None:
            existing_urls = set()

        all_urls = []
        seen_urls = set(existing_urls)
        page = 1
        consecutive_empty_pages = 0

        logger.info(f"Starting crawl for category: {category.category_name} ({category.category_url})")

        # Reset page counter for this category
        self.pages_crawled_since_restart = 0

        # First page - get total products with retry logic
        first_page_url = self.get_page_url(category.category_url, 1)
        max_retries = 2
        html_content = None
        new_urls = []

        for attempt in range(max_retries + 1):
            html_content = await self._fetch_page(first_page_url)

            if not html_content:
                logger.warning(f"Failed to fetch page 1 (attempt {attempt + 1}/{max_retries + 1})")
                if attempt < max_retries:
                    await asyncio.sleep(2)  # Wait before retry
                    continue
                logger.error(f"Failed to fetch first page for category: {category.category_name} after {max_retries + 1} attempts")
                return []

            total_products = await self.get_total_products(html_content)
            total_pages = (total_products // self.products_per_page) + 1 if total_products > 0 else self.max_pages
            total_pages = min(total_pages, self.max_pages)

            logger.info(f"Category '{category.category_name}': {total_products} products, ~{total_pages} pages")

            # Process first page
            urls = await self.extract_product_urls(html_content, first_page_url)
            new_urls = [url for url in urls if url not in seen_urls]

            # Clear HTML content immediately to free memory
            del html_content

            # If we got products, break retry loop
            if new_urls:
                break

            # If empty and not last attempt, retry with warning
            if attempt < max_retries:
                logger.warning(f"Page 1 returned 0 products (attempt {attempt + 1}/{max_retries + 1}), retrying...")
                await asyncio.sleep(2)

        all_urls.extend(new_urls)
        seen_urls.update(new_urls)

        if not new_urls:
            consecutive_empty_pages += 1
        else:
            consecutive_empty_pages = 0

        logger.info(f"Page 1/{total_pages}: Found {len(new_urls)} new products")

        # Continue with remaining pages
        for page in range(2, total_pages + 1):
            if consecutive_empty_pages >= 3:
                logger.info(f"Stopping early - {consecutive_empty_pages} consecutive empty pages")
                break

            # Restart browser every 50 pages to avoid detection (for long categories)
            self.pages_crawled_since_restart += 1
            if self.restart_browser_callback and self.pages_crawled_since_restart >= 50:
                logger.info(f"  ⏸ Restarting browser after {self.pages_crawled_since_restart} pages...")
                new_handler = await self.restart_browser_callback()
                # Update self with new handler's crawler
                self.crawler = new_handler.crawler
                self.pages_crawled_since_restart = 0

            await asyncio.sleep(self.delay_between_pages)

            page_url = self.get_page_url(category.category_url, page)
            
            # Retry logic for empty pages
            max_retries = 2
            new_urls = []
            
            for attempt in range(max_retries + 1):
                html_content = await self._fetch_page(page_url)

                if not html_content:
                    logger.warning(f"Failed to fetch page {page} (attempt {attempt + 1}/{max_retries + 1})")
                    if attempt < max_retries:
                        await asyncio.sleep(2)  # Wait before retry
                        continue
                    consecutive_empty_pages += 1
                    break

                urls = await self.extract_product_urls(html_content, page_url)
                new_urls = [url for url in urls if url not in seen_urls]
                
                # Clear HTML content immediately to free memory
                del html_content

                # If we got products, break retry loop
                if new_urls:
                    break
                
                # If empty and not last attempt, retry with warning
                if attempt < max_retries:
                    logger.warning(f"Page {page} returned 0 products (attempt {attempt + 1}/{max_retries + 1}), retrying...")
                    await asyncio.sleep(2)

            if not new_urls:
                consecutive_empty_pages += 1
            else:
                consecutive_empty_pages = 0
                all_urls.extend(new_urls)
                seen_urls.update(new_urls)

            logger.info(f"Page {page}/{total_pages}: Found {len(new_urls)} new products (Total: {len(all_urls)})")
            
            # Incremental save every 10 pages to prevent memory buildup
            if page % 10 == 0:
                logger.info(f"💾 Memory checkpoint at page {page} - {len(all_urls)} products collected")
                # Trigger callback if crawler provided one
                if hasattr(category, '_save_callback') and category._save_callback:
                    await category._save_callback(list(all_urls))
                
                # Clear old URL lists to free memory
                import gc
                gc.collect()

        logger.info(f"Completed category '{category.category_name}': {len(all_urls)} total products")
        return all_urls

    async def _fetch_page(self, url: str) -> Optional[str]:
        """Fetch a page using the crawler.

        Args:
            url: URL to fetch

        Returns:
            HTML content or None if failed
        """
        if not self.crawler:
            logger.error("No crawler instance available")
            return None

        try:
            # Import CrawlerRunConfig and CacheMode if available
            try:
                from crawl4ai import CrawlerRunConfig
                from crawl4ai import CacheMode
            except ImportError:
                try:
                    from crawl4ai.crawler_strategy import CrawlerRunConfig
                    CacheMode = None
                except ImportError:
                    CrawlerRunConfig = None
                    CacheMode = None

            # Lightweight JS for category pages - just basic load wait
            # Use custom JS code from handler if available
            if hasattr(self, 'get_js_wait_code'):
                js_code = self.get_js_wait_code()
            else:
                js_code = """
(async () => {
    // Wait for initial page load
    await new Promise(resolve => setTimeout(resolve, 3000));
    
    // Wait for products to appear
    let productCount = 0;
    let waitCount = 0;
    while (waitCount < 10) {
        productCount = document.querySelectorAll('a[href*="/p/"]').length;
        if (productCount > 0) break;
        await new Promise(resolve => setTimeout(resolve, 500));
        waitCount++;
    }
    
    console.log(`Found ${productCount} products before scroll`);
    
    // Scroll to trigger lazy load
    window.scrollTo(0, document.body.scrollHeight);
    await new Promise(resolve => setTimeout(resolve, 2000));
    
    // Wait for more products to load
    await new Promise(resolve => setTimeout(resolve, 3000));
    
    const finalCount = document.querySelectorAll('a[href*="/p/"]').length;
    console.log(`Found ${finalCount} products after scroll`);
    
    // Scroll back to top
    window.scrollTo(0, 0);
    await new Promise(resolve => setTimeout(resolve, 1000));
})();
            """

            if CrawlerRunConfig:
                # In crawl4ai 0.7.x, js_code should be a list of JS strings
                # Each will be executed sequentially
                config_kwargs = {
                    'js_code': [js_code] if isinstance(js_code, str) else js_code,
                    'page_timeout': 70000,  # 70 second page timeout (allows JS wait code to complete)
                    'delay_before_return_html': 25.0,  # Wait 25s after JS execution before capturing HTML (allows timeouts to complete)
                }
                # Use CacheMode.BYPASS if available (new API)
                if CacheMode:
                    config_kwargs['cache_mode'] = CacheMode.BYPASS

                config = CrawlerRunConfig(**config_kwargs)
                # Add timeout to prevent hanging
                result = await asyncio.wait_for(
                    self.crawler.arun(url=url, config=config),
                    timeout=75  # 75 second total timeout (allows JS wait code to complete)
                )
            else:
                result = await asyncio.wait_for(
                    self.crawler.arun(url=url, js_code=js_code),
                    timeout=60  # 60 second total timeout (allows JS wait code to complete)
                )

            if result.success:
                return result.html
            else:
                logger.warning(f"Failed to fetch {url}: {getattr(result, 'error_message', 'Unknown error')}")
                return None

        except asyncio.TimeoutError:
            logger.error(f"Timeout fetching {url} - page took too long to load")
            return None
        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
            return None

    def normalize_url(self, url: str, base_url: str = None) -> str:
        """Normalize a URL to absolute form.

        Args:
            url: URL to normalize (can be relative)
            base_url: Base URL for resolving relative URLs

        Returns:
            Absolute URL
        """
        if not url:
            return ""

        url = url.strip()

        # Already absolute
        if url.startswith('http://') or url.startswith('https://'):
            return url

        # Relative URL
        if url.startswith('/'):
            return f"https://{self.base_domain}{url}"

        # Use base URL if provided
        if base_url:
            from urllib.parse import urljoin
            return urljoin(base_url, url)

        return f"https://{self.base_domain}/{url}"
