"""
Base types for the TradeKit market data layer.

Classes
-------
OHLCV       — one price bar (Open, High, Low, Close, Volume)
MarketData  — a labelled collection of bars for one symbol
DataProvider — abstract interface that both CryptoDataProvider and
               StockDataProvider implement

Helper
------
detect_asset_type(symbol) — infer 'crypto' or 'equity' from symbol format
"""

from __future__ import annotations

from abc         import ABC, abstractmethod
from dataclasses import dataclass, field
from typing      import List, Optional


# ── one price bar ─────────────────────────────────────────────────────────────

@dataclass
class OHLCV:
    """
    A single OHLCV price bar.

    Attributes
    ----------
    timestamp : int    Unix timestamp in milliseconds (UTC)
    open      : float  Opening price
    high      : float  Highest price during the bar
    low       : float  Lowest price during the bar
    close     : float  Closing price
    volume    : float  Total volume traded during the bar
    """

    timestamp: int      # Unix milliseconds (UTC)
    open:      float
    high:      float
    low:       float
    close:     float
    volume:    float

    def to_list(self) -> list:
        """Return bar fields as [timestamp, open, high, low, close, volume]."""
        return [self.timestamp, self.open, self.high, self.low, self.close, self.volume]


# ── labelled collection of bars ───────────────────────────────────────────────

@dataclass
class MarketData:
    """
    A labelled collection of OHLCV bars for one symbol.

    Attributes
    ----------
    symbol     : str        Ticker in its native format ('BTC/USDT' or 'AAPL')
    asset_type : str        'crypto' or 'equity'
    exchange   : str        Source exchange/market ('binance', 'NASDAQ', etc.)
    timeframe  : str        Bar size ('1m', '5m', '1h', '1d', etc.)
    bars       : List[OHLCV] Price bars, sorted oldest → newest
    """

    symbol:     str
    asset_type: str              # 'crypto' | 'equity'
    exchange:   str              # e.g. 'binance', 'NASDAQ', 'NYSE'
    timeframe:  str              # '1d', '1h', '15m', etc.
    bars:       List[OHLCV] = field(default_factory=list)

    # ── convenience properties ────────────────────────────────────────────────

    @property
    def opens(self) -> List[float]:
        """List of open prices (oldest first)."""
        return [b.open for b in self.bars]

    @property
    def highs(self) -> List[float]:
        """List of high prices (oldest first)."""
        return [b.high for b in self.bars]

    @property
    def lows(self) -> List[float]:
        """List of low prices (oldest first)."""
        return [b.low for b in self.bars]

    @property
    def closes(self) -> List[float]:
        """List of close prices (oldest first)."""
        return [b.close for b in self.bars]

    @property
    def volumes(self) -> List[float]:
        """List of volumes (oldest first)."""
        return [b.volume for b in self.bars]

    @property
    def timestamps(self) -> List[int]:
        """List of Unix-ms timestamps (oldest first)."""
        return [b.timestamp for b in self.bars]

    @property
    def latest_close(self) -> Optional[float]:
        """Most recent closing price, or None if no bars."""
        return self.bars[-1].close if self.bars else None

    @property
    def latest_bar(self) -> Optional[OHLCV]:
        """Most recent OHLCV bar, or None if no bars."""
        return self.bars[-1] if self.bars else None

    def __len__(self) -> int:
        return len(self.bars)


# ── abstract provider interface ───────────────────────────────────────────────

class DataProvider(ABC):
    """
    Uniform interface for market data — implemented by CryptoDataProvider
    (CCXT) and StockDataProvider (Alpaca + yfinance).

    Both providers expose the same three methods so callers never need to
    know which backend is being used.
    """

    @abstractmethod
    def fetch_ohlcv(
        self,
        symbol:    str,
        timeframe: str = '1d',
        limit:     int = 200,
    ) -> MarketData:
        """
        Fetch OHLCV bars for *symbol*.

        Parameters
        ----------
        symbol    : str  Ticker in native format ('BTC/USDT' or 'AAPL')
        timeframe : str  Bar size — '1m','5m','15m','1h','4h','1d','1w'
        limit     : int  Number of bars to fetch (newest *limit* bars)

        Returns
        -------
        MarketData with bars sorted oldest → newest.
        """

    @abstractmethod
    def get_latest_price(self, symbol: str) -> float:
        """Return the most recent trade price for *symbol*."""

    @abstractmethod
    def asset_type(self) -> str:
        """Return 'crypto' or 'equity'."""


# ── helper ────────────────────────────────────────────────────────────────────

def detect_asset_type(symbol: str) -> str:
    """
    Infer asset type from symbol format.

    Crypto symbols use a base/quote pair separated by '/':
        'BTC/USDT', 'ETH/BTC', 'SOL/USDT'

    Equity symbols are plain tickers:
        'AAPL', 'TSLA', 'NVDA', 'RELIANCE.NS'

    Returns
    -------
    'crypto' if '/' is in symbol, otherwise 'equity'.
    """
    return 'crypto' if '/' in symbol else 'equity'
