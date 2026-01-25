"""
Global House category handler.

Handles crawling category pages from globalhouse.co.th to extract product URLs.
"""

import re
import json
import logging
from typing import List, Dict, Any
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse

from .base import BaseCategoryHandler, CategoryInfo

logger = logging.getLogger(__name__)


class GlobalHouseHandler(BaseCategoryHandler):
    """Handler for Global House category pages."""

    def __init__(self, crawler=None, config: Dict[str, Any] = None):
        super().__init__(crawler, config)
        # Global House shows 24 products per page by default
        self.products_per_page = config.get('products_per_page', 24) if config else 24

    @property
    def retailer_name(self) -> str:
        return "Global House"

    @property
    def base_domain(self) -> str:
        return "globalhouse.co.th"

    async def extract_product_urls(self, html_content: str, page_url: str) -> List[str]:
        """Extract product URLs from Global House category page.

        Global House product URLs follow pattern: /product/{product-id}

        Args:
            html_content: HTML content of the category page
            page_url: Current page URL

        Returns:
            List of product URLs
        """
        urls = []

        # Method 1: Extract from href patterns
        href_urls = self._extract_from_href(html_content)
        urls.extend(href_urls)

        # Method 2: Extract from JSON data if embedded
        json_urls = self._extract_from_json(html_content)
        urls.extend(json_urls)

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

    def _extract_from_href(self, html_content: str) -> List[str]:
        """Extract product URLs from href attributes."""
        urls = []

        # Pattern 1: href="/product/{name}-i.{barcode}" - main product URL format
        # Example: /product/HATARI-พัดลมปรับระดับ-18-นิ้ว-S18M1-คละสี-i.8850918003790
        href_pattern = r'href=["\'](/product/[^"\']*-i\.\d+)["\']'
        matches = re.findall(href_pattern, html_content)
        urls.extend(matches)

        # Pattern 2: href="/product/detail/{barcode}"
        # Example: /product/detail/8850918004339
        detail_pattern = r'href=["\'](/product/detail/\d+)["\']'
        matches = re.findall(detail_pattern, html_content)
        urls.extend(matches)

        # Pattern 3: href="/product/{any-path}" as fallback
        general_pattern = r'href=["\'](/product/[^"\']+)["\']'
        matches = re.findall(general_pattern, html_content)
        urls.extend(matches)

        # Pattern 4: Full URL format
        full_url_pattern = r'href=["\'](https?://(?:www\.)?globalhouse\.co\.th/product/[^"\']+)["\']'
        matches = re.findall(full_url_pattern, html_content)
        urls.extend(matches)

        return urls

    def _extract_from_json(self, html_content: str) -> List[str]:
        """Extract product URLs from embedded JSON data."""
        urls = []

        # Look for product data in script tags
        script_pattern = r'<script[^>]*type=["\']application/json["\'][^>]*>(.*?)</script>'
        matches = re.findall(script_pattern, html_content, re.DOTALL)

        for match in matches:
            try:
                data = json.loads(match)
                urls.extend(self._find_product_urls_in_json(data))
            except json.JSONDecodeError:
                continue

        # Also check for __NEXT_DATA__ if Global House uses Next.js
        next_data_pattern = r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>'
        next_match = re.search(next_data_pattern, html_content, re.DOTALL)
        if next_match:
            try:
                data = json.loads(next_match.group(1))
                urls.extend(self._find_product_urls_in_json(data))
            except json.JSONDecodeError:
                pass

        return urls

    def _find_product_urls_in_json(self, data: Any, depth: int = 0) -> List[str]:
        """Recursively find product URLs in JSON data."""
        urls = []
        if depth > 10:  # Prevent infinite recursion
            return urls

        if isinstance(data, dict):
            # Check for direct URL fields
            for key in ['url', 'href', 'link', 'productUrl', 'product_url']:
                if key in data and isinstance(data[key], str):
                    if '/product/' in data[key]:
                        urls.append(data[key])

            # Check for product ID that can be used to construct URL
            if 'productId' in data or 'product_id' in data or 'id' in data:
                product_id = data.get('productId') or data.get('product_id') or data.get('id')
                if product_id and isinstance(product_id, (int, str)):
                    urls.append(f"/product/{product_id}")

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
        path = parsed.path

        # Must contain /product/
        if '/product/' not in path:
            return False

        # Should not be a category page
        if '/category/' in path or '/catalog/' in path:
            return False

        # Valid patterns:
        # 1. /product/{name}-i.{barcode} (e.g., /product/HATARI-...-i.8850918003790)
        if re.search(r'/product/.*-i\.\d+', path):
            return True

        # 2. /product/detail/{barcode}
        if re.search(r'/product/detail/\d+', path):
            return True

        # 3. Any /product/ path that's not just the base
        if path != '/product/' and path != '/product':
            return True

        return False

    async def get_total_products(self, html_content: str) -> int:
        """Get total product count from category page.

        Args:
            html_content: HTML content of the page

        Returns:
            Total number of products (returns high estimate if not found)
        """
        # Method 1: Look for count in HTML text
        patterns = [
            r'(\d+(?:,\d+)?)\s*(?:รายการ|สินค้า|ชิ้น)',  # Thai: "1,234 items"
            r'(?:พบ|แสดง)\s*(\d+(?:,\d+)?)',  # Thai: "found/showing 1234"
            r'"total"\s*:\s*(\d+)',  # JSON total
            r'"totalProducts"\s*:\s*(\d+)',  # JSON totalProducts
            r'"count"\s*:\s*(\d+)',  # JSON count
            r'data-total=["\'](\d+)["\']',  # data attribute
            r'"totalCount"\s*:\s*(\d+)',  # JSON totalCount
            r'total["\']?\s*:\s*["\']?(\d+)',  # Flexible total field
        ]

        for pattern in patterns:
            match = re.search(pattern, html_content)
            if match:
                try:
                    total_str = match.group(1).replace(',', '')
                    total = int(total_str)
                    # Skip suspiciously low counts (likely wrong match)
                    if total < 40:
                        logger.info(f"Skipping low count {total} from pattern {pattern} - likely wrong match")
                        continue
                    logger.info(f"Found total products: {total} using pattern: {pattern}")
                    return total
                except ValueError:
                    continue

        # If we can't find total, return a high number to ensure pagination continues
        # The crawler will stop when it hits 3 consecutive empty pages anyway
        logger.info("Could not determine total products, defaulting to 9999 to enable pagination")
        return 9999

    def get_page_url(self, base_url: str, page_number: int) -> str:
        """Get URL for a specific page number.

        Global House uses ?page=X parameter.

        Args:
            base_url: Base category URL
            page_number: Page number (1-indexed)

        Returns:
            URL for the specified page
        """
        parsed = urlparse(base_url)
        query_params = parse_qs(parsed.query)

        # Set page parameter
        if page_number > 1:
            query_params['page'] = [str(page_number)]
        elif 'page' in query_params:
            del query_params['page']

        # Rebuild URL
        new_query = urlencode(query_params, doseq=True)
        new_url = urlunparse((
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            parsed.fragment
        ))

        return new_url


def load_categories_from_json(json_path: str) -> List[CategoryInfo]:
    """Load categories from gbh_categories.json file.

    Args:
        json_path: Path to the categories JSON file

    Returns:
        List of CategoryInfo objects
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    categories = []

    # Global House has flat category structure in 'categories' array
    for cat in data.get('categories', []):
        cat_id = cat.get('id')
        cat_name = cat.get('name', '')
        cat_url = cat.get('url', '')

        if cat_id and cat_url:
            categories.append(CategoryInfo(
                category_id=cat_id,
                category_name=cat_name.strip(),
                category_url=cat_url,
                path=cat_name.strip(),  # No hierarchy, just the name
                level=1
            ))

    return categories
