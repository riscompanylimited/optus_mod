"""
HomePro category handler.

Handles crawling category pages from homepro.co.th to extract product URLs.
Product URL pattern: /p/{sku}
"""

import re
import json
import logging
import asyncio
from typing import List, Dict, Any
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from .base import BaseCategoryHandler

logger = logging.getLogger(__name__)


class HomeProHandler(BaseCategoryHandler):
    """Handler for HomePro category pages."""

    def __init__(self, crawler=None, config: Dict[str, Any] = None):
        super().__init__(crawler, config)
        self.products_per_page = config.get('products_per_page', 24) if config else 24

    @property
    def retailer_name(self) -> str:
        return "HomePro"

    @property
    def base_domain(self) -> str:
        return "www.homepro.co.th"

    def get_js_wait_code(self) -> str:
        """Get JavaScript code for waiting for products to load.

        HomePro needs extra wait time for products to appear.
        Returns JS code that waits up to 40 seconds for products.
        """
        return """
        (async () => {
            console.log('HomePro: Starting wait for products...');
            const startTime = Date.now();
            const maxWaitTime = 40000; // 40 seconds max wait (increased from 20s)
            const checkInterval = 500; // Check every 500ms

            // Initial wait for page to settle
            await new Promise(resolve => setTimeout(resolve, 3000));

            // Wait for products to appear
            while (Date.now() - startTime < maxWaitTime) {
                const products = document.querySelectorAll('a[href*="/p/"]');
                if (products.length > 0) {
                    console.log(`HomePro: Found ${products.length} products after ${Date.now() - startTime}ms`);
                    break;
                }
                await new Promise(resolve => setTimeout(resolve, checkInterval));
            }

            // Additional wait for lazy loading with longer delays
            console.log('HomePro: Scrolling and waiting for lazy load...');
            window.scrollTo(0, document.body.scrollHeight / 2);
            await new Promise(resolve => setTimeout(resolve, 4000)); // Increased from 2s to 4s
            window.scrollTo(0, document.body.scrollHeight);
            await new Promise(resolve => setTimeout(resolve, 5000)); // Increased from 3s to 5s

            // Final check
            const finalCount = document.querySelectorAll('a[href*="/p/"]').length;
            console.log(`HomePro: Final product count: ${finalCount}`);

            return {
                productsFound: finalCount,
                waitTime: Date.now() - startTime
            };
        })();
        """

    async def extract_product_urls(self, html_content: str, page_url: str) -> List[str]:
        """Extract product URLs from HomePro category page.

        HomePro product URLs follow pattern: /p/{sku}
        """
        urls = []

        # Pattern 1: href="/p/{sku}"
        href_pattern = r'href=["\'](/p/\d+)["\']'
        matches = re.findall(href_pattern, html_content)
        urls.extend(matches)

        # Pattern 2: Full URL
        full_url_pattern = r'href=["\'](https?://(?:www\.)?homepro\.co\.th/p/\d+)["\']'
        matches = re.findall(full_url_pattern, html_content)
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
        # Must be /p/{sku} pattern
        return bool(re.match(r'^/p/\d+$', path))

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
