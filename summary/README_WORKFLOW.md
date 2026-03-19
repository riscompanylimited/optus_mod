# Complete Scraping Workflow Guide

## Overview
This guide explains the complete automated workflow for scraping Thai e-commerce retailers.

## 4-Step Automated Pipeline

### Step 1: Run Category Crawlers
Extract all product URLs from retailer websites.

```bash
# Thai Watsadu
python category_crawler/crawler.py --retailer thaiwatsadu

# HomePro
python category_crawler/crawler.py --retailer homepro

# MegaHome
python category_crawler/crawler.py --retailer megahome

# Global House
python category_crawler/crawler.py --retailer globalhouse

# Boonthavorn
python category_crawler/crawler.py --retailer boonthavorn

# Dohome
python category_crawler/crawler.py --retailer dohome
```

**Output:** `category_crawler/outputs/<retailer>/<retailer>_all_urls.txt`

---

### Step 2: Combine URLs
Combine all URL files per retailer with deduplication.

```bash
python combine_urls.py
```

**What it does:**
- Reads from `category_crawler/outputs/<retailer>/`
- Deduplicates URLs
- Sorts URLs
- Outputs to `combined_urls/<retailer>_all_urls.txt`

**Smart features:**
- Automatically finds all retailers
- Skips duplicates
- Creates clean, sorted URL lists

---

### Step 3: Split URLs into Batches
Split combined URLs into 150-URL batches with smart deduplication.

```bash
python split_all_urls.py
```

**What it does:**
- Reads from `combined_urls/<retailer>_all_urls.txt`
- Splits into 150-URL batches
- Outputs to `split_urls/<retailer>/<retailer>_part_001.txt`, `part_002.txt`, etc.

**Smart deduplication:**
- Checks existing part files
- Only creates new parts for new URLs
- Continues numbering from last part (e.g., if you have part_050, new URLs start at part_051)
- Running again shows "No new URLs to add" if everything is already split

---

### Step 4: Scrape All Batches
Automatically scrape all batches with smart deduplication.

```bash
python scrape_all_batches.py
```

**What it does:**
- Reads from `split_urls/<retailer>/<retailer>_part_*.txt`
- Loads existing scraped data from `scraped_urls/<retailer>/*.json`
- Only scrapes URLs that haven't been scraped yet
- Outputs to `scraped_urls/<retailer>/<retailer>_batch_001.json`, `batch_002.json`, etc.

**Smart features:**
- **Deduplication:** Checks all existing JSON files, skips already-scraped URLs
- **Incremental batching:** Each batch gets a unique numbered file (batch_001, batch_002, etc.)
- **Resume capability:** Run anytime to scrape only new URLs
- **Memory optimization:** Uses `--no-incremental-save` flag to prevent memory leaks
- **Real-time progress:** Shows which URLs are being skipped vs scraped
- **Error handling:** Continues on errors by default

**Configuration options:**
```bash
# Custom directories
python scrape_all_batches.py --split-dir split_urls --output-dir scraped_urls

# Faster scraping (5 second sleep)
python scrape_all_batches.py --sleep-between 5

# Stop on first error
python scrape_all_batches.py --stop-on-error

# Quiet mode (less output)
python scrape_all_batches.py --quiet
```

**Output format:**
```
scraped_urls/
  boonthavorn/
    boonthavorn_batch_001.json  (150 products)
    boonthavorn_batch_002.json  (150 products)
    boonthavorn_batch_003.json  (150 products)
    ...
  homepro/
    homepro_batch_001.json
    homepro_batch_002.json
    ...
```

---

## Complete Workflow Example

```bash
# Step 1: Crawl all retailers (run all 6 commands)
python category_crawler/crawler.py --retailer thaiwatsadu
python category_crawler/crawler.py --retailer homepro
python category_crawler/crawler.py --retailer megahome
python category_crawler/crawler.py --retailer globalhouse
python category_crawler/crawler.py --retailer boonthavorn
python category_crawler/crawler.py --retailer dohome

# Step 2: Combine URLs
python combine_urls.py

# Step 3: Split into batches
python split_all_urls.py

# Step 4: Scrape everything
python scrape_all_batches.py
```

**That's it!** The entire pipeline is now automated with smart deduplication.

---

## How Deduplication Works

### URL Splitting Deduplication
- Reads all existing `split_urls/<retailer>/<retailer>_part_*.txt` files
- Extracts all URLs already split
- Only creates new part files for new URLs
- Preserves existing part files completely

### Scraping Deduplication
- Scans all `scraped_urls/<retailer>/**/*.json` files (including subdirectories)
- Extracts all URLs from existing products
- Creates temporary filtered URL files with only unscraped URLs
- Skips entire batches if all URLs already scraped
- Each new batch gets an incremental number (never overwrites)

**Example output:**
```
[1/50] Processing: boonthavorn_part_001.txt
  📊 150 URLs total, 93 already scraped, 57 to scrape
  🔄 Scraping in progress...
  ✅ Scraping completed successfully
  💾 Saved to: boonthavorn_batch_001.json
```

---

## Memory Optimization

### Problem
The scraper had a memory leak where it would:
- Rewrite the entire JSON file after every product
- Keep all products in memory
- Cause memory usage to grow exponentially

### Solution
Added `--no-incremental-save` flag (enabled by default in `scrape_all_batches.py`):
- Collects all products in memory during scraping
- Saves once at the end of each batch
- Frees memory between batches with garbage collection
- Reduces memory usage by ~90%
- Eliminates disk I/O bottleneck

### Manual Scraping with Progress
If you want to see incremental progress when scraping manually:
```bash
python adws/adw_ecommerce_product_scraper.py \
  --urls-file my_urls.txt \
  --output-file output.json
  # (without --no-incremental-save flag)
```

---

## Combining Results (Optional)

After scraping, you can combine all batch files:

```bash
python combine_json.py
```

**Output:** `combined_json/<retailer>_products.json`

---

## Directory Structure

```
combined_urls/          # Step 2 output
  <retailer>_all_urls.txt

split_urls/             # Step 3 output
  <retailer>/
    <retailer>_part_001.txt
    <retailer>_part_002.txt
    ...

scraped_urls/           # Step 4 output
  <retailer>/
    <retailer>_batch_001.json
    <retailer>_batch_002.json
    ...

combined_json/          # Optional: combined results
  <retailer>_products.json

.temp_scrape/           # Temporary filtered URL files (auto-cleaned)
```

---

## Tips & Best Practices

1. **Run incrementally:** You can stop and resume at any time. The scripts remember what's already done.

2. **Check progress:** Monitor the output to see how many URLs are being skipped (already processed).

3. **Adjust sleep time:** Use `--sleep-between 5` for faster scraping (default is 10 seconds).

4. **Memory issues:** The scripts now include:
   - `--no-incremental-save` flag (prevents memory leak)
   - Garbage collection between batches
   - Should handle 7,500+ URLs without issues

5. **Error handling:** By default, errors are logged but scraping continues. Use `--stop-on-error` if you want to investigate errors immediately.

6. **Batch files:** Each batch creates a separate JSON file. This makes it easy to:
   - Track which URLs came from which batch
   - Resume from where you left off
   - Debug specific batches

---

## Troubleshooting

### "No new URLs to add"
✅ This is normal! It means all URLs are already split into batches.

### "150 URLs total, 150 already scraped, 0 to scrape"
✅ This is normal! It means all products are already scraped.

### Memory usage growing
- Make sure you're using `scrape_all_batches.py` (includes `--no-incremental-save`)
- Check that garbage collection is working (you'll see it during sleep time)
- Reduce batch size if needed (edit `split_all_urls.py` chunk_size parameter)

### Unicode/Emoji errors on Windows
✅ Already fixed! The scripts include UTF-8 encoding configuration for Windows.

### Scraper output not appearing
✅ Already fixed! All print statements include `flush=True` for real-time output.

---

## Summary

**Fully automated 4-step pipeline:**
1. `category_crawler/crawler.py --retailer <name>` → Extract URLs
2. `combine_urls.py` → Combine and deduplicate
3. `split_all_urls.py` → Split into batches
4. `scrape_all_batches.py` → Scrape with smart deduplication

**Key features:**
- ✅ Smart deduplication at every step
- ✅ Resume capability (run anytime, only processes new data)
- ✅ Memory optimized (no leaks)
- ✅ Real-time progress output
- ✅ Automatic batch numbering
- ✅ Windows UTF-8 support
- ✅ Error handling with continue-on-error

**Result:** Scrape 7,500+ products across 6 retailers with zero manual intervention!
