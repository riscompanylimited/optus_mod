"""
Boonthavorn category handler.

Handles crawling category pages from boonthavorn.com to extract product URLs.
Product URL pattern: /{brand}-{sku} at root level
Example: /kohler-1061579
"""

import re
import json
import logging
from typing import List, Dict, Any
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from .base import BaseCategoryHandler

logger = logging.getLogger(__name__)


class BoonthavornHandler(BaseCategoryHandler):
    """Handler for Boonthavorn category pages."""

    def __init__(self, crawler=None, config: Dict[str, Any] = None):
        super().__init__(crawler, config)
        self.products_per_page = config.get('products_per_page', 24) if config else 24

    @property
    def retailer_name(self) -> str:
        return "Boonthavorn"

    @property
    def base_domain(self) -> str:
        return "www.boonthavorn.com"

    async def extract_product_urls(self, html_content: str, page_url: str) -> List[str]:
        """Extract product URLs from Boonthavorn category page.

        Boonthavorn product URLs follow pattern: /{brand}-{sku}
        where sku is a numeric ID at the end (e.g., /kohler-1061579)
        """
        urls = []
        
        logger.info(f"Extracting products from: {page_url}")

        # Method 1: Extract from __NEXT_DATA__ JSON (most reliable for Next.js sites)
        next_data_pattern = r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>'
        next_match = re.search(next_data_pattern, html_content, re.DOTALL)
        if next_match:
            try:
                next_data = json.loads(next_match.group(1))
                json_urls = self._find_product_urls_in_json(next_data)
                logger.debug(f"Method 1 (__NEXT_DATA__): Found {len(json_urls)} URLs")
                urls.extend(json_urls)
            except json.JSONDecodeError:
                pass

        # Method 2: href patterns - product URLs ending with -{digits}
        # Pattern: any path ending with -\d+ (could be nested or at root)
        # Example: /kohler-1061579, /bathroom/kohler-1061579, /tiles/product-123456
        href_pattern = r'href=["\'](/[a-zA-Z0-9\-/_]*[a-zA-Z][a-zA-Z0-9\-]*-\d+)["\']'
        matches = re.findall(href_pattern, html_content)
        logger.debug(f"Method 2 (href pattern): Found {len(matches)} URLs")
        urls.extend(matches)

        # Method 3: Full URL with product pattern
        full_url_pattern = r'href=["\'](https?://(?:www\.)?boonthavorn\.com/[a-zA-Z0-9\-/_]*[a-zA-Z][a-zA-Z0-9\-]*-\d+)["\']'
        matches = re.findall(full_url_pattern, html_content)
        urls.extend(matches)

        # Method 4: Look in JSON/script data for product URLs
        json_url_pattern = r'"(?:url|href|link)":\s*"(/[a-zA-Z0-9\-/_]*[a-zA-Z][a-zA-Z0-9\-]*-\d+)"'
        matches = re.findall(json_url_pattern, html_content)
        urls.extend(matches)

        # Method 5: Look for product links with data attributes
        data_pattern = r'data-(?:url|href)=["\'](/[a-zA-Z0-9\-/_]*[a-zA-Z][a-zA-Z0-9\-]*-\d+)["\']'
        matches = re.findall(data_pattern, html_content)
        urls.extend(matches)

        # Normalize and deduplicate
        normalized_urls = []
        seen = set()
        for url in urls:
            normalized = self.normalize_url(url)
            if normalized and normalized not in seen:
                if self._is_product_url(normalized):
                    normalized_urls.append(normalized)
                    seen.add(normalized)
        
        logger.info(f"Total extracted: {len(normalized_urls)} unique product URLs")
        if normalized_urls:
            logger.debug(f"Sample URLs: {normalized_urls[:3]}")

        return normalized_urls

    def _find_product_urls_in_json(self, data, depth: int = 0) -> List[str]:
        """Recursively find product URLs in JSON data."""
        urls = []
        if depth > 15:
            return urls

        if isinstance(data, dict):
            # Check for product URL fields
            for key in ['url', 'href', 'link', 'productUrl', 'slug']:
                if key in data and isinstance(data[key], str):
                    val = data[key]
                    # Check if it looks like a product URL (ends with digits)
                    if re.search(r'-\d+$', val):
                        urls.append(val)

            # Check for product ID/SKU to construct URL
            sku = data.get('sku') or data.get('productId') or data.get('id')
            slug = data.get('slug') or data.get('name', '').replace(' ', '-').lower()
            if sku and slug and isinstance(sku, (int, str)):
                urls.append(f"/{slug}-{sku}")

            # Recurse into nested objects
            for value in data.values():
                urls.extend(self._find_product_urls_in_json(value, depth + 1))

        elif isinstance(data, list):
            for item in data:
                urls.extend(self._find_product_urls_in_json(item, depth + 1))

        return urls

    def _is_product_url(self, url: str) -> bool:
        """Check if URL is a product page URL."""
        parsed = urlparse(url)
        path = parsed.path.lower()

        # Must end with -{digits} pattern (product SKU)
        if not re.search(r'-\d+$', path):
            return False

        # Known category-only paths to exclude (without -digits at end)
        # These are paths that are definitely categories, not products
        category_only_paths = [
            '/bathroom/', '/kitchen/', '/lighting/', '/furniture/',
            '/garden/', '/electrical/', '/tiles/', '/paint/',
            '/boonthavorn-wall-floor/', '/shop-by-', '/furniture-lifestyle/'
        ]
        
        # If path is exactly a category path (ends with trailing slash or no digits), exclude it
        for cat_path in category_only_paths:
            if path == cat_path.rstrip('/') or path == cat_path:
                return False

        # If it ends with -digits, it's likely a product regardless of depth
        # Examples: /kohler-1061579, /bathroom/toto-123456, /tiles/product-789
        return True

    async def _fetch_page(self, url: str):
        """Override fetch to add longer wait times for Boonthavorn's slow-loading products."""
        if not self.crawler:
            logger.error("No crawler instance available")
            return None

        try:
            # Import required classes
            try:
                from crawl4ai import CrawlerRunConfig, CacheMode
            except ImportError:
                try:
                    from crawl4ai.crawler_strategy import CrawlerRunConfig
                    CacheMode = None
                except ImportError:
                    CrawlerRunConfig = None
                    CacheMode = None

            # Extended wait time for Boonthavorn - products load very slowly
            js_code = """
(async () => {
    // Much longer initial wait for Boonthavorn's slow loading
    await new Promise(resolve => setTimeout(resolve, 8000));

    // Scroll incrementally to trigger lazy loading
    const scrollHeight = document.body.scrollHeight;
    const viewportHeight = window.innerHeight;
    let currentPosition = 0;

    while (currentPosition < scrollHeight) {
        currentPosition += viewportHeight * 0.5;
        window.scrollTo(0, currentPosition);
        // Longer wait between scrolls for Boonthavorn
        await new Promise(resolve => setTimeout(resolve, 1000));
    }

    // Scroll to bottom and wait longer
    window.scrollTo(0, document.body.scrollHeight);
    await new Promise(resolve => setTimeout(resolve, 4000));

    // Scroll back to top
    window.scrollTo(0, 0);
    await new Promise(resolve => setTimeout(resolve, 1500));
    
    // Final wait to ensure all products are loaded
    await new Promise(resolve => setTimeout(resolve, 3000));
})();
            """

            if CrawlerRunConfig:
                config_kwargs = {
                    'js_code': js_code,
                    'wait_for': "() => document.readyState === 'complete'",
                }
                if CacheMode:
                    config_kwargs['cache_mode'] = CacheMode.BYPASS

                config = CrawlerRunConfig(**config_kwargs)
                result = await self.crawler.arun(url=url, config=config)
            else:
                result = await self.crawler.arun(url=url, js_code=js_code)

            if result.success:
                return result.html
            else:
                logger.warning(f"Failed to fetch {url}: {getattr(result, 'error_message', 'Unknown error')}")
                return None

        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
            return None

    async def get_total_products(self, html_content: str) -> int:
        """Get total product count from category page."""
        patterns = [
            r'"total"\s*:\s*(\d+)',
            r'"totalCount"\s*:\s*(\d+)',
            r'(\d+(?:,\d+)?)\s*(?:รายการ|สินค้า)',
            r'"productCount"\s*:\s*(\d+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, html_content)
            if match:
                try:
                    return int(match.group(1).replace(',', ''))
                except ValueError:
                    continue
        return 0

    def get_page_url(self, base_url: str, page_number: int) -> str:
        """Get URL for a specific page number."""
        parsed = urlparse(base_url)
        query_params = parse_qs(parsed.query)

        if page_number > 1:
            query_params['page'] = [str(page_number)]
        elif 'page' in query_params:
            del query_params['page']

        new_query = urlencode(query_params, doseq=True)
        return urlunparse((
            parsed.scheme, parsed.netloc, parsed.path,
            parsed.params, new_query, parsed.fragment
        ))
