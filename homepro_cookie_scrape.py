#!/usr/bin/env python3
"""
Scrape HomePro using cookies from your real Chrome browser.

INSTRUCTIONS:
1. Open Chrome and visit https://www.homepro.co.th/p/1004209
2. Wait for the page to fully load (you should see the product)
3. Press F12 -> Network tab -> refresh the page
4. Click any request to homepro.co.th -> Headers -> copy "Cookie:" value
5. Paste it into COOKIE_STRING below
"""
import requests
import json
import sys
import re

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# ============================================================
# PASTE YOUR COOKIE STRING HERE (from Chrome DevTools)
# Example: "cf_clearance=xxxx; _ga=xxxx; ..."
# ============================================================
COOKIE_STRING = ""
# ============================================================

TEST_URL = "https://www.homepro.co.th/p/1004209"

if not COOKIE_STRING.strip():
    print("=" * 60)
    print("SETUP REQUIRED - Follow these steps:")
    print("=" * 60)
    print()
    print("1. Open Chrome (not headless - your normal browser)")
    print("2. Go to: https://www.homepro.co.th/p/1004209")
    print("3. Wait for the product page to fully load")
    print("4. Press F12 to open DevTools")
    print("5. Click the 'Network' tab")
    print("6. Press F5 to refresh")
    print("7. Click the first request (homepro.co.th)")
    print("8. Scroll down to 'Request Headers'")
    print("9. Find 'cookie:' - right-click -> Copy value")
    print("10. Paste it into COOKIE_STRING in this file")
    print()
    print("The key cookie you need is: cf_clearance=...")
    print("This proves to Cloudflare that you're a human.")
    sys.exit(1)

# Parse cookie string into dict
cookies = {}
for part in COOKIE_STRING.split(';'):
    part = part.strip()
    if '=' in part:
        k, v = part.split('=', 1)
        cookies[k.strip()] = v.strip()

print(f"Loaded {len(cookies)} cookies")
cf_clearance = cookies.get('cf_clearance', '')
if cf_clearance:
    print(f"cf_clearance found: {cf_clearance[:30]}...")
else:
    print("WARNING: No cf_clearance cookie found - may still be blocked")

# Use same headers as Chrome
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Ch-Ua": '"Not A(Brand";v="99", "Google Chrome";v="121", "Chromium";v="121"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
}

print(f"\nFetching: {TEST_URL}")
resp = requests.get(TEST_URL, headers=headers, cookies=cookies, timeout=15)
print(f"Status: {resp.status_code}, Size: {len(resp.content):,} bytes")

if resp.status_code == 200:
    html = resp.text
    is_cf = "cf-turnstile" in html or "cloudflare" in html.lower()
    has_price = "฿" in html or "บาท" in html
    has_product = "product" in html.lower()

    print(f"Cloudflare challenge: {is_cf}")
    print(f"Has price (฿/บาท): {has_price}")
    print(f"Has product content: {has_product}")

    if not is_cf and has_price:
        print("\n✅ SUCCESS! Got real product page!")
        with open("homepro_cookie_test.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("Saved to homepro_cookie_test.html")

        # Try to extract price from JSON-LD
        ld_matches = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL)
        for ld in ld_matches:
            try:
                data = json.loads(ld)
                print(f"\nJSON-LD found: {json.dumps(data, ensure_ascii=False, indent=2)[:500]}")
            except:
                pass
    else:
        print("\n❌ Still blocked or no product data")
        # Show first 300 chars
        text = re.sub(r'<[^>]+>', ' ', html)
        text = ' '.join(text.split())
        print(f"Page text preview: {text[:300]}")
else:
    print(f"❌ HTTP {resp.status_code}")
    print(resp.text[:300])
