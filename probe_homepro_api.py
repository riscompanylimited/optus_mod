#!/usr/bin/env python3
"""
Probe HomePro API endpoints directly with requests (no browser).
HomePro is a React SPA - it loads product data from JSON APIs.
If we find the API, we bypass Cloudflare completely.
"""
import requests
import json
import sys

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

PRODUCT_ID = "1004209"  # from URL https://www.homepro.co.th/p/1004209

# Realistic browser headers
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer": "https://www.homepro.co.th/",
    "Origin": "https://www.homepro.co.th",
    "Connection": "keep-alive",
}

# Common API endpoint patterns to try
CANDIDATES = [
    f"https://www.homepro.co.th/api/product/{PRODUCT_ID}",
    f"https://www.homepro.co.th/api/products/{PRODUCT_ID}",
    f"https://www.homepro.co.th/api/v1/product/{PRODUCT_ID}",
    f"https://www.homepro.co.th/api/v2/product/{PRODUCT_ID}",
    f"https://www.homepro.co.th/api/catalog/product/{PRODUCT_ID}",
    f"https://www.homepro.co.th/graphql",  # GraphQL endpoint
    f"https://www.homepro.co.th/api/item/{PRODUCT_ID}",
    f"https://www.homepro.co.th/api/sku/{PRODUCT_ID}",
    f"https://api.homepro.co.th/product/{PRODUCT_ID}",
    f"https://api.homepro.co.th/v1/product/{PRODUCT_ID}",
    f"https://www.homepro.co.th/_next/data/product/{PRODUCT_ID}.json",  # Next.js
    f"https://www.homepro.co.th/p/{PRODUCT_ID}.json",
]

session = requests.Session()
session.headers.update(HEADERS)

print(f"Probing HomePro API for product ID: {PRODUCT_ID}\n")
print("=" * 60)

found = False
for url in CANDIDATES:
    try:
        resp = session.get(url, timeout=10, allow_redirects=True)
        content_type = resp.headers.get("Content-Type", "")
        size = len(resp.content)

        status_line = f"[{resp.status_code}] {size:>7} bytes  {url}"

        if resp.status_code == 200 and "json" in content_type:
            print(f"✅ {status_line}")
            try:
                data = resp.json()
                print(f"   JSON keys: {list(data.keys()) if isinstance(data, dict) else type(data).__name__}")
                # Save it
                with open(f"homepro_api_response_{PRODUCT_ID}.json", "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                print(f"   Saved to: homepro_api_response_{PRODUCT_ID}.json")
            except Exception as e:
                print(f"   Could not parse JSON: {e}")
                print(f"   Raw response: {resp.text[:200]}")
            found = True
        elif resp.status_code == 200:
            # 200 but not JSON - might still be useful
            is_cf = "cloudflare" in resp.text.lower() or "cf-ray" in str(resp.headers).lower()
            cf_note = " (Cloudflare page)" if is_cf else ""
            print(f"⚠️  {status_line}  type={content_type[:40]}{cf_note}")
        elif resp.status_code == 404:
            print(f"   {status_line}")
        else:
            print(f"   {status_line}  type={content_type[:30]}")

    except requests.exceptions.ConnectionError:
        print(f"   [ERR] Connection refused: {url}")
    except requests.exceptions.Timeout:
        print(f"   [TMO] Timeout: {url}")
    except Exception as e:
        print(f"   [EXC] {url}: {e}")

print("\n" + "=" * 60)
if found:
    print("Found API endpoint! Check homepro_api_response_*.json")
else:
    print("No direct API found. Trying to sniff from page source...")

    # Last resort: try fetching the page as plain requests and look for API URLs in JS
    try:
        resp = session.get(f"https://www.homepro.co.th/p/{PRODUCT_ID}", timeout=10)
        if resp.status_code == 200 and "cloudflare" not in resp.text.lower():
            print("Got page without Cloudflare block!")
            # Look for API URLs in the JS bundle references
            import re
            api_refs = re.findall(r'["\'](/api/[^"\']+)["\']', resp.text)
            if api_refs:
                print(f"Found API references in page: {set(api_refs)}")
        else:
            print(f"Page returned {resp.status_code} - still Cloudflare blocked")
    except Exception as e:
        print(f"Page fetch error: {e}")
