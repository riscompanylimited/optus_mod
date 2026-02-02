"""
HardwareWarehouse category handler.

Handles crawling category pages from hardwarehouse.co.th to extract product URLs.
Product URL pattern: /product/{sku}
"""

import re
import json
import logging
from typing import List, Dict, Any
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from .base import BaseCategoryHandler

logger = logging.getLogger(__name__)


class HardwareWarehouseHandler(BaseCategoryHandler):
    """Handler for HardwareWarehouse category pages."""

    def __init__(self, crawler=None, config: Dict[str, Any] = None):
        super().__init__(crawler, config)
        self.products_per_page = config.get('products_per_page', 16) if config else 16  # 4x4 grid = 16 products

    @property
    def retailer_name(self) -> str:
        return "HardwareWarehouse"

    @property
    def base_domain(self) -> str:
        return "www.hardwarehouse.co.th"

    async def extract_product_urls(self, html_content: str, page_url: str) -> List[str]:
        """Extract product URLs from HardwareWarehouse category page.

        HardwareWarehouse product URLs follow pattern: /product/{sku}
        """
        urls = []

        # Pattern 1: href="/product/{sku}"
        href_pattern = r'href=["\'](/product/[^"\']+)["\']'
        matches = re.findall(href_pattern, html_content)
        logger.debug(f"Pattern 1 found {len(matches)} matches")
        urls.extend(matches)

        # Pattern 2: Full URL
        full_url_pattern = r'href=["\'](https?://(?:www\.)?hardwarehouse\.co\.th/product/[^"\']+)["\']'
        matches = re.findall(full_url_pattern, html_content)
        logger.debug(f"Pattern 2 found {len(matches)} matches")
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

        logger.info(f"Extracted {len(normalized_urls)} product URLs from {page_url}")
        return normalized_urls

    def _is_product_url(self, url: str) -> bool:
        """Check if URL is a product page URL."""
        parsed = urlparse(url)
        path = parsed.path.lower()
        # Must be /product/{sku} pattern
        return bool(re.match(r'^/product/[^/]+$', path))

    async def get_total_products(self, html_content: str) -> int:
        """Get total product count from category page.

        For HardwareWarehouse, we can't reliably detect the total count from pagination
        (it's capped at 100 pages) or from the HTML (no clear total count element).

        Returns 0 to let the crawler use max_pages and stop on consecutive empty pages.
        """
        # HardwareWarehouse doesn't show a reliable total count
        # Just return 0 to crawl until we hit empty pages
        logger.info(f"HardwareWarehouse: Will crawl until consecutive empty pages (no reliable total count)")
        return 0

    def get_page_url(self, base_url: str, page_number: int) -> str:
        """Get URL for a specific page number.

        HardwareWarehouse uses page parameter in URL, but navigation still requires
        clicking through the category hierarchy + pagination link.
        """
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

        HardwareWarehouse navigation flow:
        1. Click parent category_search to expand
        2. Click child childcategory to show products
        3. Handle pagination if needed
        """
        return """
(async () => {
    console.log('HardwareWarehouse: Starting hierarchical navigation...');

    // Wait for initial page load
    await new Promise(resolve => setTimeout(resolve, 3000));

    // Extract category from URL parameter
    const urlParams = new URLSearchParams(window.location.search);
    const categoryParam = urlParams.get('category');
    const pageParam = urlParams.get('page') || '1';

    if (categoryParam) {
        console.log(`HardwareWarehouse: Category: ${categoryParam}, Page: ${pageParam}`);

        // Step 1: Find and click the child category link first
        const childLink = document.querySelector(`a.childcategory[data-href="${categoryParam}"]`);
        if (childLink) {
            console.log('HardwareWarehouse: Found childcategory link');

            // Check if parent is expanded - if not, find and click parent first
            const parentLi = childLink.closest('li.has-children');
            if (parentLi && !parentLi.classList.contains('expanded')) {
                // Find the parent category_search link
                const parentLink = parentLi.querySelector('a.category_search');
                if (parentLink) {
                    console.log('HardwareWarehouse: Clicking parent category first...');
                    parentLink.click();
                    await new Promise(resolve => setTimeout(resolve, 2000));
                }
            }

            // Now click the child category
            console.log('HardwareWarehouse: Clicking child category...');
            childLink.click();
            await new Promise(resolve => setTimeout(resolve, 5000));
        } else {
            // Try subcategory or main category
            const subcategoryLink = document.querySelector(`a.subcategory[data-href="${categoryParam}"]`);
            const mainLink = document.querySelector(`a.category_search[data-href="${categoryParam}"]`);

            const targetLink = subcategoryLink || mainLink;
            if (targetLink) {
                console.log(`HardwareWarehouse: Found ${subcategoryLink ? 'subcategory' : 'main category'} link`);
                targetLink.click();
                await new Promise(resolve => setTimeout(resolve, 5000));
            } else {
                console.log('HardwareWarehouse: WARNING - Could not find category link');
            }
        }

        // Step 2: Handle pagination if not page 1
        if (pageParam !== '1') {
            console.log(`HardwareWarehouse: Navigating to page ${pageParam}...`);
            await new Promise(resolve => setTimeout(resolve, 2000));

            // Check if already on the correct page
            const activePage = document.querySelector('ul.pagination li.page-item.active span.page-link');
            const currentPage = activePage ? activePage.textContent.trim() : '1';

            if (currentPage !== pageParam) {
                // Find and click the pagination link
                const pageLink = document.querySelector(`ul.pagination a.page-link[href*="page=${pageParam}"]`);
                if (pageLink) {
                    console.log(`HardwareWarehouse: Clicking page ${pageParam} link...`);
                    pageLink.click();
                    await new Promise(resolve => setTimeout(resolve, 5000));
                } else {
                    console.log(`HardwareWarehouse: WARNING - Could not find page ${pageParam} link`);
                }
            } else {
                console.log(`HardwareWarehouse: Already on page ${pageParam}`);
            }
        }
    }

    // Wait for products to appear
    await new Promise(resolve => setTimeout(resolve, 3000));

    // Scroll to trigger lazy loading
    for (let i = 0; i < 2; i++) {
        window.scrollTo(0, document.body.scrollHeight / 2);
        await new Promise(resolve => setTimeout(resolve, 1500));
        window.scrollTo(0, document.body.scrollHeight);
        await new Promise(resolve => setTimeout(resolve, 2000));
    }

    // Scroll back to top
    window.scrollTo(0, 0);
    await new Promise(resolve => setTimeout(resolve, 1000));

    // Count products
    const products = document.querySelectorAll('a[href*="/product/"]');
    console.log(`HardwareWarehouse: Final product count: ${products.length}`);
})();
"""
