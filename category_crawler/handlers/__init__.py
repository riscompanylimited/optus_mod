"""
Category crawler handlers for different e-commerce retailers.
"""

from .base import BaseCategoryHandler, CategoryInfo, CrawlProgress
from .loaders import load_categories_universal
from .thaiwatsadu import ThaiWatsaduHandler
from .globalhouse import GlobalHouseHandler
from .homepro import HomeProHandler
from .dohome import DoHomeHandler
from .boonthavorn import BoonthavornHandler
from .megahome import MegaHomeHandler
from .hardwarehouse import HardwareWarehouseHandler

__all__ = [
    'BaseCategoryHandler',
    'CategoryInfo',
    'CrawlProgress',
    'load_categories_universal',
    'ThaiWatsaduHandler',
    'GlobalHouseHandler',
    'HomeProHandler',
    'DoHomeHandler',
    'BoonthavornHandler',
    'MegaHomeHandler',
    'HardwareWarehouseHandler',
]
