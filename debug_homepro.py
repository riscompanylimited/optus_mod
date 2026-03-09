#!/usr/bin/env python3
"""Quick debug: fetch one HomePro URL and save the raw HTML to see what we get."""
import asyncio
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'adws'))

from adw_modules.crawl4ai_wrapper import Crawl4AIWrapper, create_simple_config

TEST_URL = "https://www.homepro.co.th/p/1004209"

async def main():
    config = create_simple_config(
        max_concurrent=1,
        delay_between_requests=1.0,
        timeout=30,
        headless=True,
        use_browser=True,
    )

    print(f"Fetching: {TEST_URL}")
    async with Crawl4AIWrapper(config) as wrapper:
        # No wait_for - just get raw page
        result = await wrapper.scrape_url(TEST_URL, wait_for=None)

    print(f"Success: {result.success}")
    print(f"Content length: {len(result.content or '')}")
    print(f"HTML length: {len(result.html or '')}")
    print(f"Error: {result.error_message}")

    if result.html:
        out = "debug_homepro.html"
        with open(out, "w", encoding="utf-8") as f:
            f.write(result.html)
        print(f"HTML saved to: {out}")

        # Quick content check
        html = result.html
        checks = {
            "Contains price symbol ฿": "฿" in html,
            "Contains 'price' class": "price" in html.lower(),
            "Contains JSON-LD": "application/ld+json" in html,
            "Contains 'captcha'": "captcha" in html.lower(),
            "Contains 'blocked'": "blocked" in html.lower(),
            "Contains 'robot'": "robot" in html.lower(),
            "Contains 'cloudflare'": "cloudflare" in html.lower(),
            "Contains product name": "homepro" in html.lower(),
            "Body text length": str(len(html)),
        }
        print("\nContent checks:")
        for label, val in checks.items():
            print(f"  {label}: {val}")
    else:
        print("No HTML received!")

asyncio.run(main())
