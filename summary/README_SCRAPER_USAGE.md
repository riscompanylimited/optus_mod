# E-commerce Product Scraper - Usage Instructions

## Installation Complete ✅

The scraper has been successfully installed with all dependencies:
- uv package manager
- Python 3.12 environment
- Playwright browsers
- All required packages

## How to Run the Scraper

### Option 1: Use the convenience script (Recommended)
```bash
# The run_scraper.sh script automatically handles PATH and output directory
./run_scraper.sh --url "https://www.thaiwatsadu.com/th/product/..."
```

### Option 2: Use uv directly (after restarting terminal)
```bash
# You MUST restart your terminal first for PATH to take effect
uv run adws/adw_ecommerce_product_scraper.py --url "https://www.thaiwatsadu.com/th/product/..." --output-file ./results/products.json
```

### Option 3: Run with explicit PATH (works immediately)
```bash
export PATH="$HOME/.local/bin:$PATH" && \
uv run adws/adw_ecommerce_product_scraper.py --url "https://www.thaiwatsadu.com/th/product/..." --output-file ./results/products.json
```

## Important Notes

1. **Always specify an output file with a directory path** (e.g., `./results/products.json`). This prevents file path errors.

2. **Output files are created in the results folder**:
   - Retailer-specific files: `./results/thai_watsadu.json`, `./results/homepro.json`, etc.
   - Combined output: `./results/products.json`
   - Additional formats: `cc_raw_output.json`, `cc_final_object.json`

3. **The scraper supports these retailers**:
   - Thai Watsadu
   - HomePro
   - Lazada
   - Shopee
   - Generic e-commerce sites

## Example Usage

```bash
# Single product
./run_scraper.sh --url "https://www.thaiwatsadu.com/th/product/..."

# Multiple products from a file
./run_scraper.sh --urls-file product_urls.txt --output-file ./results/batch_products.json

# With custom settings
./run_scraper.sh \
  --url "https://www.homepro.co.th/product/..." \
  --max-concurrent 5 \
  --delay 2.0 \
  --output-file ./results/homepro_products.json
```

## Troubleshooting

If you get "command not found: uv" error:
1. Restart your terminal, OR
2. Use the `run_scraper.sh` script which handles this automatically

If you get a "No such file or directory" error:
1. Make sure your output file includes a directory path (e.g., `./results/products.json`)
2. The `run_scraper.sh` script handles this automatically