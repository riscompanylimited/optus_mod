"""
Makro Pro category handler.

Handles crawling category pages from makro.pro to extract product URLs.
Product URL pattern: /th/p/{handle}-{shopify_id}
Only processes categories with category_type == "subcategory" (not "brand").
"""

import re
import logging
import asyncio
from typing import List, Dict, Any
from urllib.parse import urlparse, urlunparse

from .base import BaseCategoryHandler

logger = logging.getLogger(__name__)


class MakroHandler(BaseCategoryHandler):
    """Handler for Makro Pro category pages."""

    def __init__(self, crawler=None, config: Dict[str, Any] = None):
        super().__init__(crawler, config)
        self.products_per_page = 20

    @property
    def retailer_name(self) -> str:
        return "Makro"

    @property
    def base_domain(self) -> str:
        return "www.makro.pro"

    def get_js_wait_code(self) -> str:
        """Not used — MakroHandler overrides crawl_category directly."""
        return ""

    def get_page_url(self, base_url: str, page_number: int) -> str:
        """Unused for Makro — pagination handled in crawl_category override."""
        return base_url

    async def crawl_category(self, category, existing_urls=None) -> List[str]:
        """Crawl all pages of a Makro category in a single browser session.

        Loads the category page once, collects products, then clicks 'next'
        to advance pages without reloading — much faster than reloading per page.
        """
        if existing_urls is None:
            existing_urls = set()

        if not self.crawler:
            logger.error("No crawler instance available")
            return []

        try:
            from crawl4ai import CrawlerRunConfig, CacheMode
        except ImportError:
            logger.error("crawl4ai not available")
            return []

        base_url = category.category_url
        all_urls: List[str] = []
        seen_urls = set(existing_urls)
        max_pages = self.max_pages

        # JS: collect product URLs across all pages by clicking "next", then inject
        # all collected hrefs into a hidden DOM element so crawl4ai captures them.
        estimated_seconds = max_pages * 6 + 15
        js_collect_all = (
            "(async () => {"
            "window.__makro_done__ = false;"
            "const collected = new Set();"
            "function collect() {"
            "  document.querySelectorAll('a[href*=\"/th/p/\"]').forEach(a => {"
            "    let h = a.getAttribute('href') || '';"
            "    if (h.includes('?')) h = h.split('?')[0];"
            "    if (h) collected.add(h);"
            "  });"
            "  console.log('Makro collect: ' + collected.size);"
            "}"
            "async function waitP(ms) {"
            "  const s = Date.now();"
            "  while (Date.now()-s < ms) {"
            "    if (document.querySelectorAll('a[href*=\"/th/p/\"]').length > 0) return true;"
            "    await new Promise(r => setTimeout(r, 300));"
            "  }"
            "  return false;"
            "}"
            "await new Promise(r => setTimeout(r, 3000));"
            "await waitP(25000);"
            "collect();"
            f"const maxPages = {max_pages};"
            "let totalProducts = 0;"
            "const m = document.body.innerText.match(/\\u0e2d\\u0e07 ([\\d,]+)/);"
            "if (m) totalProducts = parseInt(m[1].replace(/,/g,''));"
            "const totalPages = totalProducts > 0 ? Math.ceil(totalProducts/20) : maxPages;"
            "const pagesToCrawl = Math.min(totalPages, maxPages);"
            "console.log('Makro: total=' + totalProducts + ' pages=' + pagesToCrawl);"
            "for (let pg = 2; pg <= pagesToCrawl; pg++) {"
            "  const btn = document.querySelector('[data-test-id=\"cypress-component-test-paginationNextButton\"]');"
            "  if (!btn || btn.disabled) { console.log('Makro: no next btn'); break; }"
            "  btn.click();"
            "  console.log('Makro: -> page ' + pg);"
            "  await new Promise(r => setTimeout(r, 2500));"
            "  await waitP(15000);"
            "  window.scrollTo(0, document.body.scrollHeight);"
            "  await new Promise(r => setTimeout(r, 800));"
            "  collect();"
            "}"
            "const div = document.createElement('div');"
            "div.id = '__makro_collected__';"
            "div.style.display = 'none';"
            "div.innerHTML = Array.from(collected).map(u => '<a href=\"' + u + '\">p</a>').join('');"
            "document.body.appendChild(div);"
            "window.__makro_done__ = true;"
            "console.log('Makro done: ' + collected.size + ' URLs');"
            "})()"
        )

        logger.info(f"Crawling Makro category: {category.category_name} ({base_url}) — est. {estimated_seconds}s for {max_pages} pages")

        config = CrawlerRunConfig(
            js_code=[js_collect_all],
            wait_for="() => window.__makro_done__ === true",
            page_timeout=max(120000, estimated_seconds * 1000 + 30000),
            delay_before_return_html=2.0,
            cache_mode=CacheMode.BYPASS,
        )

        try:
            result = await asyncio.wait_for(
                self.crawler.arun(url=base_url, config=config),
                timeout=600,  # 10 min for large categories with many pages
            )
        except asyncio.TimeoutError:
            logger.error(f"Timeout crawling {base_url}")
            return []
        except Exception as e:
            logger.error(f"Error crawling {base_url}: {e}")
            return []

        if not result.success:
            logger.warning(f"Failed to fetch {base_url}: {getattr(result, 'error_message', '')}")
            return []

        # Extract URLs from the returned HTML
        urls = await self.extract_product_urls(result.html or '', base_url)
        new_urls = [u for u in urls if u not in seen_urls]
        seen_urls.update(new_urls)
        all_urls.extend(new_urls)

        logger.info(f"Completed Makro category '{category.category_name}': {len(all_urls)} products")
        return all_urls

    async def extract_product_urls(self, html_content: str, page_url: str) -> List[str]:
        """Extract product URLs from Makro Pro category page.

        Product URLs: /th/p/{handle}-{shopify_id}
        """
        urls = []

        # Match href="/th/p/..." or href="https://www.makro.pro/th/p/..."
        patterns = [
            r'href=["\'](/th/p/[^"\'?]+)',
            r'href=["\'](https?://(?:www\.)?makro\.pro/th/p/[^"\'?]+)',
        ]
        for pattern in patterns:
            matches = re.findall(pattern, html_content)
            urls.extend(matches)

        # Normalize and deduplicate — strip query strings
        normalized = []
        seen = set()
        for url in urls:
            # Strip query params (info=... tracking params)
            if '?' in url:
                url = url[:url.index('?')]
            full = self.normalize_url(url)
            if full and full not in seen and self._is_product_url(full):
                normalized.append(full)
                seen.add(full)

        return normalized

    def _is_product_url(self, url: str) -> bool:
        parsed = urlparse(url)
        return bool(re.match(r'^/th/p/', parsed.path))

    async def get_total_products(self, html_content: str) -> int:
        """Extract total product count from 'แสดงสินค้า 1-20 ของ 422' text."""
        patterns = [
            r'ของ\s+([\d,]+)',          # Thai: "ของ 422"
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

