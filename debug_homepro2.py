#!/usr/bin/env python3
"""Debug: catch the exact traceback of the encoding error."""
import asyncio
import sys
import os
import traceback

# Force UTF-8 on stdout/stderr first
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'adws'))

from crawl4ai import AsyncWebCrawler
from crawl4ai import BrowserConfig, CrawlerRunConfig

TEST_URL = "https://www.homepro.co.th/p/1004209"

async def main():
    browser_config = BrowserConfig(
        headless=True,
        verbose=False,  # Disable verbose to suppress crawl4ai internal prints
    )

    print(f"Fetching: {TEST_URL}")
    async with AsyncWebCrawler(config=browser_config) as crawler:
        try:
            run_config = CrawlerRunConfig(
                wait_until='domcontentloaded',
                wait_for="() => document.body.innerText.length > 100",
                page_timeout=20000,
            )
            result = await crawler.arun(url=TEST_URL, config=run_config)
            print(f"Success: {result.success}")
            print(f"HTML length: {len(result.html or '')}")
            if result.html:
                html = result.html
                print(f"Contains price symbol: {'฿' in html}")
                print(f"Contains JSON-LD: {'application/ld+json' in html}")
                print(f"Contains captcha: {'captcha' in html.lower()}")
                print(f"Contains cloudflare: {'cloudflare' in html.lower()}")
                print(f"Contains 'blocked': {'blocked' in html.lower()}")
                # Save it
                with open("debug_homepro.html", "w", encoding="utf-8") as f:
                    f.write(html)
                print("Saved to debug_homepro.html")
                # Show first 500 chars of body text
                import re
                body_text = re.sub(r'<[^>]+>', ' ', html)
                body_text = ' '.join(body_text.split())
                print(f"\nFirst 300 chars of text:\n{body_text[:300]}")
        except Exception as e:
            print(f"ERROR: {e}")
            traceback.print_exc()

asyncio.run(main())
