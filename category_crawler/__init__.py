"""
Category Crawler - Discover product URLs from e-commerce category pages.

This module crawls category pages from supported retailers and extracts
all product URLs for use with the existing product scraper.
"""

from .handlers import BaseCategoryHandler, ThaiWatsaduHandler

__all__ = ['BaseCategoryHandler', 'ThaiWatsaduHandler']
