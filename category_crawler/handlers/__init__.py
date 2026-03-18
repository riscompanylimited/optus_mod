"""
Category crawler handlers for different e-commerce retailers.
"""

from .base import BaseCategoryHandler, CategoryInfo, CrawlProgress
from .loaders import load_categories_universal, load_makro_categories
from .thaiwatsadu import ThaiWatsaduHandler
from .globalhouse import GlobalHouseHandler
from .homepro import HomeProHandler
from .dohome import DoHomeHandler
from .boonthavorn import BoonthavornHandler
from .megahome import MegaHomeHandler
from .hardwarehouse import HardwareWarehouseHandler
from .makro import MakroHandler

__all__ = [
    'BaseCategoryHandler',
    'CategoryInfo',
    'CrawlProgress',
    'load_categories_universal',
    'load_makro_categories',
    'ThaiWatsaduHandler',
    'GlobalHouseHandler',
    'HomeProHandler',
    'DoHomeHandler',
    'BoonthavornHandler',
    'MegaHomeHandler',
    'HardwareWarehouseHandler',
    'MakroHandler',
]
