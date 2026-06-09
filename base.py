"""
data/base.py
------------
Abstract interface every data provider implements, so the rest of the scanner
never cares where candles come from. Add a Bybit/CoinGlass provider later by
implementing this same interface.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd


class DataProvider(ABC):
    name: str = "base"

    @abstractmethod
    def liquid_universe(self, top_n: int, min_age_days: int) -> list[dict]:
        """
        Return a ranked list of liquid futures-tradable symbols, each:
            {symbol, quote_volume_24h, open_interest (optional), listed_days}
        Most liquid first.
        """

    @abstractmethod
    def daily_candles(self, symbol: str, limit: int) -> pd.DataFrame:
        """
        Return up to `limit` daily candles as a DataFrame indexed by UTC open
        time with columns: open, high, low, close, volume. Most recent last.
        The still-forming (today) candle should be excluded by the caller if
        analyzing closed candles only.
        """
