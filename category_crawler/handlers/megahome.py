"""
MegaHome category handler.

Handles crawling category pages from megahome.co.th to extract product URLs.
Product URL pattern: /p/{sku}
"""

import re
import json
import logging
from typing import List, Dict, Any
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from .base import BaseCategoryHandler

logger = logging.getLogger(__name__)


class MegaHomeHandler(BaseCategoryHandler):
    """Handler for MegaHome category pages."""

    def __init__(self, crawler=None, config: Dict[str, Any] = None):
        super().__init__(crawler, config)
        self.products_per_page = config.get('products_per_page', 24) if config else 24

    @property
    def retailer_name(self) -> str:
        return "MegaHome"

    @property
    def base_domain(self) -> str:
        return "www.megahome.co.th"

    async def extract_product_urls(self, html_content: str, page_url: str) -> List[str]:
        """Extract product URLs from MegaHome category page.

        MegaHome product URLs follow pattern: /p/{sku}
        """
        urls = []

        # Pattern 1: href="/p/{sku}"
        href_pattern = r'href=["\'](/p/\d+)["\']'
        matches = re.findall(href_pattern, html_content)
        urls.extend(matches)

        # Pattern 2: Full URL
        full_url_pattern = r'href=["\'](https?://(?:www\.)?megahome\.co\.th/p/\d+)["\']'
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

    def get_js_wait_code(self) -> str:
        """Get JavaScript code for waiting for products to load.

        MegaHome needs extra wait time for all products to appear.
        This uses a simpler synchronous approach with multiple scroll-and-wait steps.
        """
        return """
// MegaHome: Scroll through page slowly to trigger lazy loading
console.log('MegaHome: Starting scroll sequence...');

// Initial wait for page to settle
setTimeout(() => {
    console.log('MegaHome: Initial count:', document.querySelectorAll('a[href*="/p/"]').length);
    window.scrollTo(0, document.body.scrollHeight / 4);
}, 2000);

// Scroll to 50% after delay
setTimeout(() => {
    console.log('MegaHome: After 25% scroll:', document.querySelectorAll('a[href*="/p/"]').length);
    window.scrollTo(0, document.body.scrollHeight / 2);
}, 6000);

// Scroll to 75% after delay
setTimeout(() => {
    console.log('MegaHome: After 50% scroll:', document.querySelectorAll('a[href*="/p/"]').length);
    window.scrollTo(0, document.body.scrollHeight * 3 / 4);
}, 10000);

// Scroll to bottom after delay
setTimeout(() => {
    console.log('MegaHome: After 75% scroll:', document.querySelectorAll('a[href*="/p/"]').length);
    window.scrollTo(0, document.body.scrollHeight);
}, 14000);

// Scroll back to top to trigger any missed items
setTimeout(() => {
    console.log('MegaHome: After bottom scroll:', document.querySelectorAll('a[href*="/p/"]').length);
    window.scrollTo(0, 0);
}, 18000);

// Log final count after all scrolls
setTimeout(() => {
    const finalCount = document.querySelectorAll('a[href*="/p/"]').length;
    console.log(`MegaHome: Final product count: ${finalCount}`);
}, 22000);
"""
