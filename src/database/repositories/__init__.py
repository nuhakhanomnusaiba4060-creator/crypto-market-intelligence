"""Public repository interfaces."""

from src.database.repositories.assets import AssetRepository
from src.database.repositories.data_sources import DataSourceRepository
from src.database.repositories.market_data import MarketDataRepository
from src.database.repositories.news import NewsRepository
from src.database.repositories.onchain import OnChainMetricRepository
from src.database.repositories.macro import MacroDataRepository

__all__ = [
    "AssetRepository",
    "DataSourceRepository",
    "MarketDataRepository",
    "NewsRepository",
    "OnChainMetricRepository",
    "MacroDataRepository",
]
