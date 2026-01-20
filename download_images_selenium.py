#!/usr/bin/env python3
"""
Download product images from product_detail JSON files.

This script downloads images for products and organizes them by retailer.
It's re-runnable - will skip already downloaded images.

Usage:
    python download_images_selenium.py
    python download_images_selenium.py --retailer boonthavorn
"""

import json
import os
import hashlib
import logging
import time
import argparse
from pathlib import Path
from tqdm.auto import tqdm
from urllib.parse import urlparse, parse_qs, unquote
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
import cloudscraper

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('download_images.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# Sites with bot protection configuration
SITES_NEEDING_COOKIES = {
    'boonthavorn': 'https://www.boonthavorn.com/',
}

SITES_NEEDING_CLOUDSCRAPER = ['thaiwatsadu']

def extract_real_url(url):
    """Extract real URL from Next.js proxy"""
    if '_next/image?url=' in url:
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        if 'url' in params:
            return unquote(params['url'][0])
    return url

def url_to_filename(url):
    """Convert URL to unique filename using hash"""
    url_hash = hashlib.md5(url.encode()).hexdigest()[:16]
    real_url = extract_real_url(url)
    parsed = urlparse(real_url)
    path = unquote(parsed.path)
    original_name = os.path.basename(path)
    ext = os.path.splitext(original_name)[1] if original_name else ''
    if not ext or len(ext) > 5:
        ext = '.jpg'
    return f"{url_hash}{ext}"

def get_cookies_with_selenium(base_url):
    """Use Selenium to get valid cookies (bypass bot protection)"""
    print("🌐 Getting cookies with Selenium (bypassing bot protection)...")

    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

    driver = webdriver.Chrome(options=chrome_options)

    try:
        driver.get(base_url)
        time.sleep(3)  # Wait for bot protection to resolve
        cookies = driver.get_cookies()
        print(f"✅ Got {len(cookies)} cookies from browser")
        return cookies
    finally:
        driver.quit()

def create_session(cookies=None):
    """Create a requests session with retry logic"""
    session = requests.Session()

    # Retry strategy: retry on connection errors and 500+ status codes
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS"]
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    # Set headers to mimic a browser
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
    })

    # Add cookies from Selenium if provided
    if cookies:
        for cookie in cookies:
            session.cookies.set(cookie['name'], cookie['value'], domain=cookie.get('domain', ''))

    return session

def download_image_with_requests(session, url, folder):
    """Download image using requests"""
    try:
        # Skip invalid URLs
        if not url or not isinstance(url, str):
            return None

        # Skip icons/SVG/YouTube/Line/social media
        if any(x in url.lower() for x in ['icon', 'svg', 'youtube', 'ytimg', 'line.me', 'facebook.com', 'twitter.com']):
            return None

        # Skip placeholder/empty images (URLs with just query params, no actual path)
        if '/media/catalog/product/?' in url or '/media/catalog/product/?auto=' in url:
            return None

        # Skip logo images
        if '/images/logo.png' in url or 'logo.png' in url.lower():
            return None

        # Skip brand logos from Boonthavorn (amasty shopby option images)
        if '/amasty/shopby/option_images/' in url.lower():
            return None

        # Skip loading gifs and placeholder images
        if any(x in url.lower() for x in ['loading-btv', 'image-no-review', '.gif']):
            return None

        # Skip Thaiwatsadu UI graphics (not product images)
        if any(x in url.lower() for x in ['/images/pdp/', 'packprice_th', 'buymore_th']):
            return None

        # Skip small thumbnails (30x30, 40x40 etc.)
        if '/resized/30x30/' in url or '/resized/40x40/' in url:
            return None

        # Generate filename
        filename = url_to_filename(url)
        filepath = folder / filename

        # Skip if exists
        if filepath.exists():
            return str(filepath)

        # Extract real URL
        real_url = extract_real_url(url)

        # Download image with timeout
        response = session.get(real_url, timeout=10, stream=True)
        response.raise_for_status()

        # Check if it's actually an image (by content-type or extension)
        content_type = response.headers.get('Content-Type', '').lower()
        image_extensions = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.tiff')

        is_image_content = content_type.startswith('image/')
        is_image_extension = real_url.lower().endswith(image_extensions)
        is_octet_stream = 'application/octet-stream' in content_type

        # Accept if: has image content-type, OR has image extension with octet-stream
        # Skip HTML/text responses silently (common for blocked/protected images)
        if 'text/html' in content_type or 'text/plain' in content_type:
            return None

        if not (is_image_content or (is_image_extension and is_octet_stream)):
            # Only log warnings for unexpected content types
            if content_type and 'application/json' not in content_type:
                logger.debug(f"Skipping non-image URL: {url} (Content-Type: {content_type})")
            return None

        # Save image
        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        return str(filepath)

    except requests.exceptions.RequestException as e:
        # Suppress common expected errors (social media blocks, bot protection)
        if 'line.me' in url.lower() or 'facebook.com' in url.lower():
            return None
        logger.error(f"Failed to download {url}: {str(e)}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error downloading {url}: {str(e)}")
        return None


def load_downloaded_skus(mapping_file):
    """Load already downloaded SKUs from mapping file"""
    if not mapping_file.exists():
        return set()
    
    try:
        with open(mapping_file, 'r', encoding='utf-8') as f:
            mapping = json.load(f)
        return set(mapping.keys())
    except Exception as e:
        logger.warning(f"Could not load existing mapping: {e}")
        return set()


def process_retailer(retailer, product_detail_dir, output_dir, mapping_dir):
    """Process images for a single retailer"""
    
    retailer_lower = retailer.lower()
    product_file = product_detail_dir / f"{retailer_lower}.json"
    
    if not product_file.exists():
        print(f"   ⚠️  Product file not found: {product_file}")
        return False
    
    # Create output directories
    image_folder = output_dir / retailer_lower
    image_folder.mkdir(parents=True, exist_ok=True)
    mapping_dir.mkdir(parents=True, exist_ok=True)
    
    mapping_file = mapping_dir / f"{retailer_lower}_image_paths.json"
    
    # Load products
    with open(product_file, 'r', encoding='utf-8') as f:
        products = json.load(f)
    
    print(f"\n📦 Processing {retailer}:")
    print(f"   📄 Found {len(products):,} products")
    
    # Load already downloaded SKUs
    downloaded_skus = load_downloaded_skus(mapping_file)
    if downloaded_skus:
        print(f"   📊 Found {len(downloaded_skus):,} already downloaded")
    
    # Setup session
    cookies = None
    if retailer_lower in SITES_NEEDING_COOKIES:
        cookies = get_cookies_with_selenium(SITES_NEEDING_COOKIES[retailer_lower])
    
    if retailer_lower in SITES_NEEDING_CLOUDSCRAPER:
        session = cloudscraper.create_scraper()
    else:
        session = create_session(cookies=cookies)
    
    # Load existing mapping
    image_map = {}
    if mapping_file.exists():
        try:
            with open(mapping_file, 'r', encoding='utf-8') as f:
                image_map = json.load(f)
        except:
            pass
    
    # Download images
    success = 0
    failed = 0
    skipped = 0
    
    for product in tqdm(products, desc=f"{retailer} images"):
        try:
            sku = product.get('sku', '')
            
            # Skip if already downloaded
            if sku in downloaded_skus:
                skipped += 1
                continue
            
            images = product.get('images', [])
            
            if not images:
                failed += 1
                continue
            
            image_paths = []
            for url in images[:3]:  # First 3 images
                # Skip logo/icon images
                if '/images/logo.png' in url or 'logo.png' in url.lower():
                    continue
                
                filepath = download_image_with_requests(session, url, image_folder)
                if filepath:
                    image_paths.append(filepath)
            
            if image_paths:
                image_map[sku] = image_paths
                success += 1
                
                # Save progress after each successful download
                try:
                    with open(mapping_file, 'w', encoding='utf-8') as f:
                        json.dump(image_map, f, indent=2, ensure_ascii=False)
                except Exception as e:
                    logger.error(f"Failed to save progress: {e}")
            else:
                failed += 1
        except Exception as e:
            logger.error(f"Error processing product {sku}: {str(e)}")
            failed += 1
            continue
    
    # Final save
    with open(mapping_file, 'w', encoding='utf-8') as f:
        json.dump(image_map, f, indent=2, ensure_ascii=False)
    
    session.close()
    
    print(f"   ✅ Downloaded: {success:,} products")
    if skipped > 0:
        print(f"   ⏭️  Skipped: {skipped:,} (already downloaded)")
    if failed > 0:
        print(f"   ⚠️  Failed: {failed:,}")
    print(f"   💾 Mapping saved: {mapping_file.name}")
    
    return True


def main():
    parser = argparse.ArgumentParser(
        description='Download product images from product_detail files'
    )
    parser.add_argument(
        '--retailer',
        type=str,
        help='Process only specific retailer (e.g., boonthavorn)'
    )
    parser.add_argument(
        '--product-detail-dir',
        type=Path,
        default=Path('product_detail'),
        help='Directory containing product JSON files (default: product_detail)'
    )
    parser.add_argument(
        '--output-dir',
        type=Path,
        default=Path('downloaded_images'),
        help='Output directory for images (default: downloaded_images)'
    )
    parser.add_argument(
        '--mapping-dir',
        type=Path,
        default=Path('image_mappings'),
        help='Directory for image path mappings (default: image_mappings)'
    )
    
    args = parser.parse_args()
    
    product_detail_dir = args.product_detail_dir
    output_dir = args.output_dir
    mapping_dir = args.mapping_dir
    
    if not product_detail_dir.exists():
        print(f"❌ Product detail directory not found: {product_detail_dir}")
        return
    
    print("="*80)
    print("📥 Download Product Images")
    print("="*80)
    print(f"📁 Product detail directory: {product_detail_dir}")
    print(f"📁 Output directory: {output_dir}")
    print(f"📁 Mapping directory: {mapping_dir}")
    
    # Find retailers to process
    if args.retailer:
        retailers = [args.retailer]
    else:
        # Find all JSON files in product_detail
        json_files = list(product_detail_dir.glob("*.json"))
        retailers = [f.stem for f in json_files]
    
    if not retailers:
        print("\n⚠️  No retailers found")
        return
    
    print(f"📦 Found {len(retailers)} retailer(s): {', '.join(retailers)}")
    
    # Process each retailer
    success_count = 0
    for retailer in retailers:
        if process_retailer(retailer, product_detail_dir, output_dir, mapping_dir):
            success_count += 1
    
    print("\n" + "="*80)
    print(f"🎉 Done! Processed {success_count}/{len(retailers)} retailer(s)")
    print(f"📁 Images: {output_dir}")
    print(f"📁 Mappings: {mapping_dir}")
    print(f"📝 Log: download_images.log")
    print("="*80)


if __name__ == '__main__':
    main()
