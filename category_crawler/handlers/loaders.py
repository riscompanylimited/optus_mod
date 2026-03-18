"""
Category loaders for different retailer JSON formats.

All retailers use `is_deepest: true` to mark leaf categories.
"""

import json
import logging
from typing import List
from .base import CategoryInfo

logger = logging.getLogger(__name__)


def load_categories_universal(json_path: str) -> List[CategoryInfo]:
    """Universal loader that detects and handles all retailer formats.

    Supports:
    - Thai Watsadu: category_id / child_category_id
    - Global House: category_id / child_category_id
    - HomePro: category_code / child_category_code
    - MegaHome: category_code / child_category_code
    - DoHome: category_slug / child_category_id
    - Boonthavorn: category_slug / child_category_id

    Args:
        json_path: Path to the categories JSON file

    Returns:
        List of CategoryInfo for deepest (leaf) categories only
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    categories = []

    def get_category_id(node: dict) -> str:
        """Extract category ID from node, handling different field names."""
        # Try different ID field names
        cat_id = (
            node.get('category_id') or
            node.get('child_category_id') or
            node.get('category_code') or
            node.get('child_category_code') or
            node.get('category_slug') or
            ''
        )
        return str(cat_id) if cat_id else ''

    def get_category_name(node: dict) -> str:
        """Extract category name from node."""
        return (
            node.get('category_name') or
            node.get('child_category_name') or
            ''
        ).strip()

    def get_category_url(node: dict) -> str:
        """Extract category URL from node."""
        return (
            node.get('category_url') or
            node.get('child_category_url') or
            ''
        ).strip()

    def extract_deepest(node: dict, parent_path: str = ""):
        """Recursively find deepest categories."""
        name = get_category_name(node)
        current_path = f"{parent_path} > {name}" if parent_path else name

        is_deepest = node.get('is_deepest', False)

        if is_deepest:
            cat_id = get_category_id(node)
            cat_url = get_category_url(node)
            level = node.get('level', 1)

            if cat_id and cat_url:
                categories.append(CategoryInfo(
                    category_id=cat_id,
                    category_name=name,
                    category_url=cat_url,
                    path=current_path.strip(),
                    level=level
                ))

        # Process children
        children = node.get('children', [])
        for child in children:
            extract_deepest(child, current_path)

    # Process top-level categories
    for top_category in data:
        extract_deepest(top_category)

    logger.info(f"Loaded {len(categories)} leaf categories from {json_path}")
    return categories


def load_makro_categories(json_path: str) -> List[CategoryInfo]:
    """Loader for Makro Pro categories JSON.

    Makro uses category_type: 'subcategory' | 'brand'.
    We only want 'subcategory' leaves (subcategory nodes with no subcategory children).

    Args:
        json_path: Path to makro_complete_categories.json

    Returns:
        List of CategoryInfo for leaf subcategory nodes only
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    categories = []

    def find_leaf_subcategories(node: dict, parent_path: str = ""):
        name = (node.get('category_name') or '').strip()
        current_path = f"{parent_path} > {name}" if parent_path else name
        category_type = node.get('category_type', '')
        children = node.get('children', [])

        # Recurse into all children first
        subcat_children = [c for c in children if c.get('category_type') == 'subcategory']

        if category_type == 'subcategory':
            if not subcat_children:
                # Leaf subcategory — add it
                cat_id = str(node.get('category_id', ''))
                cat_url = (node.get('category_url') or '').strip()
                level = node.get('level', 2)
                if cat_id and cat_url:
                    categories.append(CategoryInfo(
                        category_id=cat_id,
                        category_name=name,
                        category_url=cat_url,
                        path=current_path,
                        level=level,
                    ))
            else:
                for child in subcat_children:
                    find_leaf_subcategories(child, current_path)
        else:
            # Not a subcategory node (e.g. top-level or brand) — recurse children
            for child in children:
                find_leaf_subcategories(child, current_path)

    for top in data:
        find_leaf_subcategories(top)

    logger.info(f"Loaded {len(categories)} Makro leaf subcategories from {json_path}")
    return categories
