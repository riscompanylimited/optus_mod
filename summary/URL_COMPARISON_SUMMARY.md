# URL Comparison Summary

## Results

- **Total URLs** in twdnew300.txt: **300**
- **Checked URLs**: **204** (68%)
- **Unchecked URLs**: **95** (32%)

## Files Created

- ✅ **unchecked.txt** - Contains 95 URLs that need to be scraped

## Next Steps

### Option 1: Scrape Only Unchecked URLs (Recommended)
```bash
python adws/adw_ecommerce_product_scraper.py --urls-file unchecked.txt --output-file ./results/unchecked_products.json
```

This will:
- Process only the 95 remaining URLs
- Take approximately 6-8 minutes (vs 20 minutes for all 300)
- Use the fixed browser restart logic

### Option 2: Merge Results Later
After scraping unchecked URLs, you can merge with existing results:

1. Scrape unchecked:
   ```bash
   python adws/adw_ecommerce_product_scraper.py --urls-file unchecked.txt --output-file ./results/unchecked_thai_watsadu.json
   ```

2. Merge JSON files (if needed):
   ```python
   import json

   # Load both files
   with open('results/thai_watsadu.json', 'r', encoding='utf-8') as f:
       checked = json.load(f)

   with open('results/unchecked_thai_watsadu.json', 'r', encoding='utf-8') as f:
       unchecked = json.load(f)

   # Combine
   all_products = checked + unchecked

   # Save combined
   with open('results/all_300_products.json', 'w', encoding='utf-8') as f:
       json.dump(all_products, f, ensure_ascii=False, indent=2)

   print(f"✅ Combined {len(all_products)} products")
   ```

## Breakdown

### Already Scraped (204 URLs)
These are in **checked.txt** and their data should be in:
- `results/thai_watsadu.json` (if using default naming)
- Or your custom output file

### Still Need Scraping (95 URLs)
These are in **unchecked.txt**, starting with:
1. https://thaiwatsadu.com/th/sku/60257306
2. https://thaiwatsadu.com/th/sku/60317834
3. https://thaiwatsadu.com/th/sku/60317857
...and 92 more

## Quick Command

To scrape the remaining 95 URLs with the browser fix:
```bash
python adws/adw_ecommerce_product_scraper.py --urls-file unchecked.txt --output-file ./results/remaining_products.json
```

Expected time: **~6-8 minutes** with browser restart every 10 URLs
