#!/bin/bash
# Script to run the e-commerce scraper with uv

# Add uv to PATH for this session
export PATH="$HOME/.local/bin:$PATH"

# Check if --output-file is specified and includes a directory
if [[ "$*" != *"--output-file"* ]]; then
    # Add default output file with directory if not specified
    uv run adws/adw_ecommerce_product_scraper.py "$@" --output-file ./results/products.json
else
    # Check if the output-file argument has a directory path
    if [[ "$*" =~ --output-file[[:space:]]+[^/]+\.json$ ]] || [[ "$*" =~ --output-file=([^/]+\.json)$ ]]; then
        # Replace with path that includes directory
        ARGS=$(echo "$@" | sed -E 's/--output-file[[:space:]]+([^\/]+\.json)$/--output-file .\/results\/\1/')
        ARGS=$(echo "$ARGS" | sed -E 's/--output-file=([^\/]+\.json)$/ --output-file=.\/results\/\1/')
        uv run adws/adw_ecommerce_product_scraper.py $ARGS
    else
        # Run with original arguments
        uv run adws/adw_ecommerce_product_scraper.py "$@"
    fi
fi