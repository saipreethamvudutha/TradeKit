"""
StockDataProvider — fetches OHLCV bars and live prices for
US equities (and other exchange-listed stocks).

Data sources
------------
Historical bars  : yfinance (Yahoo Finance) — free, no API key required.
                   Supports US stocks, ETFs, indices, international stocks.
Live/recent bars : Alpaca Markets Data API — free account, requires API key.
                   Covers US equities with real-time and SIP-consolidated data.

The provider tries Alpaca first for recent bars (more reliable, real-time).
Falls back to yfinance if Alpaca credentials are not configured.

Environment variables
---------------------
ALPACA_API_KEY       : Alpaca key ID   (from alpaca.markets)
ALPACA_SECRET_KEY    : Alpaca secret
ALPACA_PAPER_TRADING : 'true' | 'false'  (default: 'true')

Symbol format for yfinance
--------------------------
US stocks:          AAPL, TSLA, NVDA, MSFT
Indian NSE stocks:  RELIANCE.NS, TCS.NS
London:             SHEL.L
Indices:            ^GSPC (S&P 500), ^DJI (Dow Jones)
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone, timedelta
from typing   import Optional

from .base import OHLCV, MarketData, DataProvider

# Alpaca data endpoint (no paper/live distinction for market data)
_ALPACA_DATA_URL  = 'https://data.alpaca.markets/v2'

# Timeframe mapping: our canonical → yfinance / Alpaca formats
_YF_TF = {
    '1m': '1m',  '5m': '5m',  '15m': '15m', '30m': '30m',
    '1h': '60m', '2h': '60m', '4h': '60m',
    '1d': '1d',  '1w': '1wk', '1M': '1mo',
}
_ALPACA_TF = {
    '1m': '1Min', '5m': '5Min', '15m': '15Min', '30m': '30Min',
    '1h': '1Hour','4h': '4Hour',
    '1d': '1Day', '1w': '1Week', '1M': '1Month',
}


class StockDataProvider(DataProvider):
    """
    Market data for US and international equities.

    Tries to use Alpaca for recent data (faster, real-time).
    Falls back to yfinance for historical data (free, no API key).

    Parameters
    ----------
    alpaca_key    : str   Alpaca key ID   (default: env ALPACA_API_KEY)
    alpaca_secret : str   Alpaca secret   (default: env ALPACA_SECRET_KEY)

    Usage
    -----
    >>> from tradekit.data import StockDataProvider
    >>> provider = StockDataProvider()
    >>> data = provider.fetch_ohlcv('AAPL', timeframe='1d', limit=200)
    >>> print(data.latest_close)
    """

    def __init__(
        self,
        alpaca_key:    Optional[str] = None,
        alpaca_secret: Optional[str] = None,
    ):
        self._alpaca_key    = alpaca_key    or os.getenv('ALPACA_API_KEY', '')
        self._alpaca_secret = alpaca_secret or os.getenv('ALPACA_SECRET_KEY', '')
        # Only use Alpaca if both key and secret are provided
        self._has_alpaca    = bool(self._alpaca_key and self._alpaca_secret)

    # ── DataProvider interface ─────────────────────────────────────────────────

    def fetch_ohlcv(
        self,
        symbol:    str,
        timeframe: str = '1d',
        limit:     int = 200,
    ) -> MarketData:
        """
        Fetch OHLCV bars for an equity symbol.

        Tries Alpaca first (if credentials set), falls back to yfinance.

        Parameters
        ----------
        symbol    : str  e.g. 'AAPL', 'TSLA', 'RELIANCE.NS', '^GSPC'
        timeframe : str  e.g. '1d', '1h', '15m'
        limit     : int  Number of most-recent bars

        Returns
        -------
        MarketData with bars sorted oldest → newest.
        """
        # Try Alpaca when credentials are available and timeframe is supported.
        if self._has_alpaca and timeframe in _ALPACA_TF:
            try:
                return self._fetch_alpaca(symbol, timeframe, limit)
            except Exception:
                pass  # fall through to yfinance

        return self._fetch_yfinance(symbol, timeframe, limit)

    def get_latest_price(self, symbol: str) -> float:
        """Return the most recent close price for *symbol*."""
        data = self.fetch_ohlcv(symbol, timeframe='1d', limit=2)
        return data.latest_close

    def asset_type(self) -> str:
        return 'equity'

    # ── Alpaca implementation ─────────────────────────────────────────────────

    def _fetch_alpaca(self, symbol: str, timeframe: str, limit: int) -> MarketData:
        """Fetch bars via Alpaca Markets Data API v2."""
        try:
            import requests
        except ImportError as e:
            raise ImportError("requests is required. Install: pip install requests") from e

        tf  = _ALPACA_TF.get(timeframe, '1Day')
        end = datetime.now(timezone.utc)
        # Alpaca needs an explicit start; estimate from limit + timeframe
        days_back = max(limit * _tf_to_days(timeframe) * 2, 5)
        start = end - timedelta(days=days_back)

        url = f"{_ALPACA_DATA_URL}/stocks/{symbol}/bars"
        params = {
            'timeframe': tf,
            'start':     start.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'end':       end.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'limit':     min(limit, 10_000),
            'adjustment': 'split',    # auto-adjust for splits
            'feed':      'iex',       # IEX feed (free tier); use 'sip' for paid
        }
        headers = {
            'APCA-API-KEY-ID':     self._alpaca_key,
            'APCA-API-SECRET-KEY': self._alpaca_secret,
        }

        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        raw_bars = resp.json().get('bars', [])

        # Take only the most recent `limit` bars
        raw_bars = raw_bars[-limit:]

        bars = [
            OHLCV(
                timestamp = int(datetime.fromisoformat(
                    b['t'].replace('Z', '+00:00')).timestamp() * 1000),
                open      = float(b['o']),
                high      = float(b['h']),
                low       = float(b['l']),
                close     = float(b['c']),
                volume    = float(b['v']),
            )
            for b in raw_bars
        ]

        return MarketData(
            symbol     = symbol,
            asset_type = 'equity',
            exchange   = 'alpaca',
            timeframe  = timeframe,
            bars       = bars,
        )

    # ── yfinance implementation ───────────────────────────────────────────────

    def _fetch_yfinance(self, symbol: str, timeframe: str, limit: int) -> MarketData:
        """Fetch bars via yfinance (Yahoo Finance). No API key required."""
        try:
            import yfinance as yf
        except ImportError as e:
            raise ImportError(
                "yfinance is required for StockDataProvider without Alpaca. "
                "Install it with: pip install yfinance"
            ) from e

        tf       = _YF_TF.get(timeframe, '1d')
        days_back = max(limit * _tf_to_days(timeframe) * 2, 5)
        end_dt   = datetime.now(timezone.utc)
        start_dt = end_dt - timedelta(days=days_back)

        ticker = yf.Ticker(symbol)
        df     = ticker.history(
            start    = start_dt.strftime('%Y-%m-%d'),
            end      = end_dt.strftime('%Y-%m-%d'),
            interval = tf,
            auto_adjust = True,     # adjust for splits & dividends
            back_adjust = False,
        )

        if df.empty:
            raise ValueError(
                f"yfinance returned no data for '{symbol}' "
                f"(timeframe={timeframe}). "
                f"Check the symbol is correct (e.g. 'AAPL', 'RELIANCE.NS')."
            )

        # Take last `limit` rows
        df = df.tail(limit)

        bars = []
        for ts, row in df.iterrows():
            # ts is a pandas Timestamp — convert to Unix ms
            ts_ms = int(ts.timestamp() * 1000)
            bars.append(OHLCV(
                timestamp = ts_ms,
                open      = float(row['Open']),
                high      = float(row['High']),
                low       = float(row['Low']),
                close     = float(row['Close']),
                volume    = float(row.get('Volume', 0)),
            ))

        # Infer exchange from symbol suffix
        exchange = _infer_exchange(symbol)

        return MarketData(
            symbol     = symbol,
            asset_type = 'equity',
            exchange   = exchange,
            timeframe  = timeframe,
            bars       = bars,
        )


# ── helpers ───────────────────────────────────────────────────────────────────

def _tf_to_days(timeframe: str) -> float:
    """Approximate number of calendar days per bar."""
    mapping = {
        '1m': 1/1440, '5m': 5/1440, '15m': 15/1440, '30m': 0.5/24,
        '1h': 1/24,   '2h': 2/24,   '4h':  4/24,
        '1d': 1,      '1w': 7,      '1M':  30,
    }
    return mapping.get(timeframe, 1)


def _infer_exchange(symbol: str) -> str:
    """Guess the exchange/market from the symbol suffix."""
    if symbol.startswith('^'):
        return 'index'
    if symbol.endswith('.NS'):
        return 'NSE'
    if symbol.endswith('.BO'):
        return 'BSE'
    if symbol.endswith('.L'):
        return 'LSE'
    if symbol.endswith('.HK'):
        return 'HKEX'
    if symbol.endswith('.AX'):
        return 'ASX'
    return 'US'    # default: US equity (NYSE/NASDAQ)
