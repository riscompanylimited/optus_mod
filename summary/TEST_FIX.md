# Browser Crash Fix - Test Guide

## What Changed (v2)

### Critical Fix: Browser Restart Timing
**Problem**: Browser was restarting DURING concurrent execution, causing tasks to fail
**Solution**: Browser now restarts BETWEEN chunks, after all concurrent tasks finish

### New Execution Flow:
1. **Process 10 URLs** (with max_concurrent=2, so 2 at a time)
2. **Wait for all 10 to finish**
3. **Restart browser** (no tasks running)
4. **Process next 10 URLs**
5. Repeat...

### Changes Made:

1. **Simplified Chunking** ([adw_ecommerce_product_scraper.py:645-698])
   - Fixed chunk size to 10 URLs
   - Browser restarts after each 10-URL chunk completes
   - Clearer logic, easier to debug

2. **Retry After Crash** ([crawl4ai_wrapper.py:571-591])
   - Added `continue` after successful browser restart
   - Allows retry attempts to use fresh browser
   - Only breaks if restart itself fails

3. **Longer Stabilization** ([adw_ecommerce_product_scraper.py:691-693])
   - Increased delay from 2s to 3s after browser restart
   - Gives browser more time to fully initialize

## Test Commands

### Test with 300 URLs:
```bash
python adws/adw_ecommerce_product_scraper.py --urls-file twdnew300.txt --output-file ./results/products.json
```

### Expected Behavior:
- ✅ Process URLs 1-10
- 🔄 Restart browser message
- ✅ Process URLs 11-20
- 🔄 Restart browser message
- ✅ Process URLs 21-30
- ...continues to 300

### What You'll See:
```
Scraping products... ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━   3% 0:00:45
✅ Successfully extracted: Product Name...
✅ Successfully extracted: Product Name...
...
🔄 Restarting browser after 10 URLs to free resources...
INFO:adw_modules.crawl4ai_wrapper:Restarting Crawl4AI crawler to free resources
INFO:adw_modules.crawl4ai_wrapper:Crawl4AI crawler closed successfully
INFO:adw_modules.crawl4ai_wrapper:Crawl4AI crawler initialized successfully
✅ Browser restarted successfully
...continues...
```

### If Browser Still Crashes:
If you see:
```
WARNING:adw_modules.crawl4ai_wrapper:Browser crashed while scraping..., attempting to reinitialize...
INFO:adw_modules.crawl4ai_wrapper:Browser reinitialized successfully after crash
```

This means:
1. Browser crashed mid-chunk
2. System detected it and restarted
3. Retry attempt will now work with fresh browser

## Tuning Options

### Change Restart Frequency
Edit line 648 in `adw_ecommerce_product_scraper.py`:
```python
urls_per_chunk = 10  # Change this number
```

- **5**: Very safe, more restarts, slower
- **10**: Balanced (default)
- **20**: Fewer restarts, faster but riskier

### Change Concurrency
Command line option:
```bash
# Safest (1 URL at a time)
--max-concurrent 1

# Default (2 URLs at a time)
--max-concurrent 2

# Aggressive (3 URLs at a time - may still crash)
--max-concurrent 3
```

## Debug Mode

If still having issues, enable verbose logging:
```bash
python adws/adw_ecommerce_product_scraper.py --urls-file twdnew300.txt --output-file ./results/products.json --verbose
```

## Performance Estimates

### With max-concurrent=2, urls_per_chunk=10:
- **Per URL**: ~4-6 seconds (including delays)
- **Per chunk**: ~30-40 seconds (10 URLs)
- **Restart overhead**: ~5 seconds per restart
- **Total for 300 URLs**: ~30 chunks × 40s = ~20 minutes

### Breakdown:
- Scraping: ~15-18 minutes
- Browser restarts: ~2-3 minutes (30 restarts × 5s)
- Delays between requests: ~2-3 minutes

## Comparison

| Setting | Speed | Stability | Recommended For |
|---------|-------|-----------|-----------------|
| max_concurrent=1, chunk=5 | Slowest | Most Stable | Debugging |
| max_concurrent=2, chunk=10 | Medium | Stable | **Default** |
| max_concurrent=2, chunk=20 | Fast | Moderate | After testing |
| max_concurrent=3, chunk=20 | Fastest | Risky | Not recommended |

## Still Having Issues?

If browser still crashes frequently:

1. **Reduce concurrency to 1**:
   ```bash
   python adws/adw_ecommerce_product_scraper.py --urls-file twdnew300.txt --output-file ./results/products.json --max-concurrent 1
   ```

2. **Increase delays**:
   ```bash
   python adws/adw_ecommerce_product_scraper.py --urls-file twdnew300.txt --output-file ./results/products.json --delay 3.0
   ```

3. **Smaller chunks** (edit line 648):
   ```python
   urls_per_chunk = 5  # Very conservative
   ```

4. **Check system resources**:
   - Close other Chrome/browser instances
   - Check available RAM
   - Check CPU usage
