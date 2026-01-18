"""
Thai Watsadu category handler.

Handles crawling category pages from thaiwatsadu.com to extract product URLs.
Thai Watsadu uses Next.js with __NEXT_DATA__ containing product information.
"""

import re
import json
import logging
from typing import List, Dict, Any
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse

from .base import BaseCategoryHandler, CategoryInfo

logger = logging.getLogger(__name__)


class ThaiWatsaduHandler(BaseCategoryHandler):
    """Handler for Thai Watsadu category pages."""

    def __init__(self, crawler=None, config: Dict[str, Any] = None):
        super().__init__(crawler, config)
        # Thai Watsadu shows 24 products per page by default
        self.products_per_page = config.get('products_per_page', 24) if config else 24

    @property
    def retailer_name(self) -> str:
        return "Thai Watsadu"

    @property
    def base_domain(self) -> str:
        return "www.thaiwatsadu.com"

    async def extract_product_urls(self, html_content: str, page_url: str) -> List[str]:
        """Extract product URLs from Thai Watsadu category page.

        Thai Watsadu embeds product data in __NEXT_DATA__ script tag.
        Product URLs follow pattern: /th/{product-slug}-{product-id}

        Args:
            html_content: HTML content of the category page
            page_url: Current page URL

        Returns:
            List of product URLs
        """
        urls = []

        # Method 1: Extract from __NEXT_DATA__ JSON (most reliable)
        next_data_urls = self._extract_from_next_data(html_content)
        urls.extend(next_data_urls)

        # Method 2: Extract from href patterns as fallback
        if not urls:
            href_urls = self._extract_from_href(html_content)
            urls.extend(href_urls)

        # Normalize and deduplicate
        normalized_urls = []
        seen = set()
        for url in urls:
            normalized = self.normalize_url(url)
            if normalized and normalized not in seen:
                # Verify it's a product URL (contains product ID pattern)
                if self._is_product_url(normalized):
                    normalized_urls.append(normalized)
                    seen.add(normalized)

        return normalized_urls

    def _extract_from_next_data(self, html_content: str) -> List[str]:
        """Extract product URLs from __NEXT_DATA__ script."""
        urls = []

        next_data_pattern = r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>'
        match = re.search(next_data_pattern, html_content, re.DOTALL)

        if not match:
            return urls

        try:
            next_data = json.loads(match.group(1))

            # Navigate to product list in the data structure
            # Thai Watsadu structure: props.pageProps.productList or similar
            page_props = next_data.get('props', {}).get('pageProps', {})

            # Try different possible paths for product data
            products = []

            # Path 1: productList
            if 'productList' in page_props:
                products = page_props['productList']
            # Path 2: products
            elif 'products' in page_props:
                products = page_props['products']
            # Path 3: category.products
            elif 'category' in page_props and 'products' in page_props.get('category', {}):
                products = page_props['category']['products']
            # Path 4: data.products
            elif 'data' in page_props:
                data = page_props['data']
                if isinstance(data, dict) and 'products' in data:
                    products = data['products']
                elif isinstance(data, list):
                    products = data

            # Extract URLs from products
            for product in products:
                if isinstance(product, dict):
                    # Try different URL field names
                    url = (product.get('url') or
                           product.get('productUrl') or
                           product.get('href') or
                           product.get('link'))

                    if url:
                        urls.append(url)
                    elif 'slug' in product or 'productId' in product:
                        # Construct URL from slug/ID
                        slug = product.get('slug', '')
                        product_id = product.get('productId', product.get('id', ''))
                        if slug and product_id:
                            urls.append(f"/th/{slug}-{product_id}")
                        elif product_id:
                            urls.append(f"/th/product-{product_id}")

        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse __NEXT_DATA__ JSON: {e}")
        except Exception as e:
            logger.warning(f"Error extracting from __NEXT_DATA__: {e}")

        return urls

    def _extract_from_href(self, html_content: str) -> List[str]:
        """Extract product URLs from href attributes."""
        urls = []

        # Pattern for Thai Watsadu product URLs
        # Format: /th/{product-name}-{product-id}
        # The product ID is typically a numeric value at the end

        # Pattern 1: href with /th/ prefix and ends with number
        href_pattern = r'href=["\'](/th/[^"\']+?-\d+)["\']'
        matches = re.findall(href_pattern, html_content)
        urls.extend(matches)

        # Pattern 2: Full URL format
        full_url_pattern = r'href=["\'](https?://(?:www\.)?thaiwatsadu\.com/th/[^"\']+?-\d+)["\']'
        matches = re.findall(full_url_pattern, html_content)
        urls.extend(matches)

        return urls

    def _is_product_url(self, url: str) -> bool:
        """Check if URL is a product page URL.

        Product URLs should:
        - Contain /th/ in path
        - End with a product ID (digits)
        - Not be a category page
        """
        parsed = urlparse(url)
        path = parsed.path.lower()

        # Must have /th/ prefix
        if '/th/' not in path:
            return False

        # Should not be a category page
        if '/category/' in path:
            return False

        # Should end with product ID (digits)
        # Pattern: -{digits} at the end
        if not re.search(r'-\d+$', path):
            return False

        return True

    async def get_total_products(self, html_content: str) -> int:
        """Get total product count from category page.

        Thai Watsadu displays total count in __NEXT_DATA__ or in HTML.

        Args:
            html_content: HTML content of the page

        Returns:
            Total number of products
        """
        # Method 1: From __NEXT_DATA__
        next_data_pattern = r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>'
        match = re.search(next_data_pattern, html_content, re.DOTALL)

        if match:
            try:
                next_data = json.loads(match.group(1))
                page_props = next_data.get('props', {}).get('pageProps', {})

                # Try different paths for total count
                total = (page_props.get('totalProducts') or
                        page_props.get('total') or
                        page_props.get('productCount'))

                if total:
                    return int(total)

                # Try in category object
                category = page_props.get('category', {})
                total = category.get('totalProducts') or category.get('productCount')
                if total:
                    return int(total)

                # Try in pagination info
                pagination = page_props.get('pagination', {})
                total = pagination.get('total') or pagination.get('totalItems')
                if total:
                    return int(total)

            except (json.JSONDecodeError, ValueError, TypeError):
                pass

        # Method 2: From HTML text patterns
        # Look for patterns like "1,234 สินค้า" or "พบ 1234 รายการ"
        patterns = [
            r'(\d+(?:,\d+)?)\s*สินค้า',  # "1,234 สินค้า"
            r'พบ\s*(\d+(?:,\d+)?)\s*รายการ',  # "พบ 1234 รายการ"
            r'ทั้งหมด\s*(\d+(?:,\d+)?)',  # "ทั้งหมด 1234"
            r'"totalProducts"\s*:\s*(\d+)',  # JSON in page
            r'"total"\s*:\s*(\d+)',  # JSON total
        ]

        for pattern in patterns:
            match = re.search(pattern, html_content)
            if match:
                try:
                    # Remove commas and convert to int
                    total_str = match.group(1).replace(',', '')
                    return int(total_str)
                except ValueError:
                    continue

        # Default: Unknown total, will rely on empty page detection
        return 0

    def get_page_url(self, base_url: str, page_number: int) -> str:
        """Get URL for a specific page number.

        Thai Watsadu pagination uses ?page=X parameter.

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
    """Load categories from twd_categories.json file.

    Args:
        json_path: Path to the categories JSON file

    Returns:
        List of CategoryInfo for deepest (leaf) categories only
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    categories = []

    def extract_deepest(node: dict, parent_path: str = ""):
        """Recursively find deepest categories."""
        # Build current path
        name = node.get('category_name') or node.get('child_category_name', '')
        current_path = f"{parent_path} > {name}" if parent_path else name

        # Check if this is a deepest (leaf) category
        is_deepest = node.get('is_deepest', False)

        if is_deepest:
            cat_id = node.get('category_id') or node.get('child_category_id')
            cat_url = node.get('category_url') or node.get('child_category_url')
            level = node.get('level', 1)

            if cat_id and cat_url:
                categories.append(CategoryInfo(
                    category_id=cat_id,
                    category_name=name.strip(),
                    category_url=cat_url,
                    path=current_path.strip(),
                    level=level
                ))

        # Process children
        children = node.get('children', [])
        for child in children:
            extract_deepest(child, current_path)

    # Process top-level categories
    for top_category in data:
        extract_deepest(top_category)

    return categories
