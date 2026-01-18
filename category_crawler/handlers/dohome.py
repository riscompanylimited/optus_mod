"""
DoHome category handler.

Handles crawling category pages from dohome.co.th to extract product URLs.
Product URL pattern: /product/{product-name-slug}-{sku}
Example: /product/hula-hoop-removable-foam-cladding-no-dms-20200113-56-hd-10329102
"""

import re
import json
import logging
from typing import List, Dict, Any
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from .base import BaseCategoryHandler

logger = logging.getLogger(__name__)


class DoHomeHandler(BaseCategoryHandler):
    """Handler for DoHome category pages."""

    def __init__(self, crawler=None, config: Dict[str, Any] = None):
        super().__init__(crawler, config)
        self.products_per_page = config.get('products_per_page', 24) if config else 24

    @property
    def retailer_name(self) -> str:
        return "DoHome"

    @property
    def base_domain(self) -> str:
        return "www.dohome.co.th"

    async def extract_product_urls(self, html_content: str, page_url: str) -> List[str]:
        """Extract product URLs from DoHome category page.

        DoHome product URLs follow pattern: /product/{product-name-slug}-{sku}
        Example: /product/hula-hoop-removable-foam-cladding-no-dms-20200113-56-hd-10329102
        """
        urls = []

        # Pattern 1: href="/product/{slug}" - main product URL format
        # Products have long slugs with SKU numbers at the end
        href_pattern = r'href=["\'](/product/[^"\']+)["\']'
        matches = re.findall(href_pattern, html_content)
        for m in matches:
            # Filter out category URLs and ensure it looks like a product
            if '/category/' not in m and len(m) > 15:
                urls.append(m)

        # Pattern 2: Full URL format
        full_url_pattern = r'href=["\'](https?://(?:www\.)?dohome\.co\.th/product/[^"\']+)["\']'
        matches = re.findall(full_url_pattern, html_content)
        for m in matches:
            if '/category/' not in m:
                urls.append(m)

        # Pattern 3: Look in JSON data (for React/hydrated content)
        json_pattern = r'"url"\s*:\s*"(/product/[^"]+)"'
        matches = re.findall(json_pattern, html_content)
        urls.extend(matches)

        # Pattern 4: Look for product links in data attributes
        data_pattern = r'data-url=["\'](/product/[^"\']+)["\']'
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

        return normalized_urls

    def _is_product_url(self, url: str) -> bool:
        """Check if URL is a product page URL."""
        parsed = urlparse(url)
        path = parsed.path.lower()

        # Must not be category URL
        if '/category/' in path:
            return False

        # Must be /product/ path
        if '/product/' not in path:
            return False

        # Must have a slug (not just /product/)
        if path == '/product/' or path == '/product':
            return False

        # Product URLs typically have long slugs with SKU at the end
        # Example: /product/hula-hoop-removable-foam-cladding-no-dms-20200113-56-hd-10329102
        # Should have at least some meaningful content after /product/
        product_slug = path.replace('/product/', '')
        if len(product_slug) < 10:
            return False

        # Should contain at least one hyphen (slug format)
        if '-' not in product_slug:
            return False

        return True

    async def _fetch_page(self, url: str):
        """Override fetch to add longer wait times for DoHome's slow-loading products."""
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

            # Extended wait time for DoHome - products load slowly via JavaScript
            js_code = """
(async () => {
    // Initial wait for page structure
    await new Promise(resolve => setTimeout(resolve, 3000));
    
    // Wait for products to actually appear (up to 20 seconds)
    let waitTime = 0;
    const maxWait = 20000; // 20 seconds max
    while (waitTime < maxWait) {
        // Check if product links exist
        const productLinks = document.querySelectorAll('a[href*="/product/"]');
        if (productLinks.length > 0) {
            console.log(`Found ${productLinks.length} product links`);
            break;
        }
        await new Promise(resolve => setTimeout(resolve, 1000));
        waitTime += 1000;
    }
    
    // Additional scroll to ensure all products load
    const scrollHeight = document.body.scrollHeight;
    const viewportHeight = window.innerHeight;
    let currentPosition = 0;

    while (currentPosition < scrollHeight) {
        currentPosition += viewportHeight * 0.5;
        window.scrollTo(0, currentPosition);
        await new Promise(resolve => setTimeout(resolve, 500));
    }

    // Final wait
    await new Promise(resolve => setTimeout(resolve, 2000));
})();
            """

            if CrawlerRunConfig:
                config_kwargs = {
                    'js_code': js_code,
                    'wait_for': "() => document.readyState === 'complete'",
                    'page_timeout': 30000,  # 30 seconds timeout
                    'delay_before_return_html': 20.0,  # Wait 20 seconds before returning HTML
                }
                if CacheMode:
                    config_kwargs['cache_mode'] = CacheMode.BYPASS

                config = CrawlerRunConfig(**config_kwargs)
                result = await self.crawler.arun(url=url, config=config)
                logger.info(f"Result success: {result.success}, status_code: {getattr(result, 'status_code', 'N/A')}")
                logger.info(f"Result HTML length: {len(result.html) if result.html else 0}")
            else:
                logger.info(f"CrawlerRunConfig not available, using js_code directly")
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
