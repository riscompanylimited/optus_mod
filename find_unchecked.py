#!/usr/bin/env python3
"""
Find unchecked URLs by comparing twdnew300.txt with checked.txt
"""

def load_urls(file_path):
    """Load URLs from a file, stripping whitespace and skipping empty lines."""
    urls = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            url = line.strip()
            if url and url.startswith('http'):
                urls.append(url)
    return urls

def main():
    # Load both files
    all_urls = load_urls('twdnew300.txt')
    checked_urls = load_urls('checked.txt')

    # Convert to sets for efficient comparison
    all_urls_set = set(all_urls)
    checked_urls_set = set(checked_urls)

    # Find unchecked URLs (preserving order from original file)
    unchecked_urls = [url for url in all_urls if url not in checked_urls_set]

    # Print statistics
    print(f"Total URLs in twdnew300.txt: {len(all_urls)}")
    print(f"Checked URLs: {len(checked_urls)}")
    print(f"Unchecked URLs: {len(unchecked_urls)}")
    print()

    # Save unchecked URLs to file
    output_file = 'unchecked.txt'
    with open(output_file, 'w', encoding='utf-8') as f:
        for url in unchecked_urls:
            f.write(url + '\n')

    print(f"✅ Saved {len(unchecked_urls)} unchecked URLs to: {output_file}")
    print()

    # Show first 10 unchecked URLs as preview
    if unchecked_urls:
        print("Preview of unchecked URLs (first 10):")
        for i, url in enumerate(unchecked_urls[:10], 1):
            print(f"  {i}. {url}")
        if len(unchecked_urls) > 10:
            print(f"  ... and {len(unchecked_urls) - 10} more")

if __name__ == "__main__":
    main()
