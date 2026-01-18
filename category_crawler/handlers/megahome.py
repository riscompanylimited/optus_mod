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
