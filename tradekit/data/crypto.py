"""
CryptoDataProvider — fetches OHLCV bars and live prices for
cryptocurrency pairs via the CCXT unified exchange library.

Supports any of the 100+ exchanges CCXT wraps (Binance, Coinbase,
Kraken, OKX, Bybit, …).  Set EXCHANGE_ID in .env to choose.

Environment variables
---------------------
EXCHANGE_ID         : ccxt exchange id  (default: 'binance')
EXCHANGE_API_KEY    : exchange API key  (optional for public endpoints)
EXCHANGE_API_SECRET : exchange secret   (optional for public endpoints)
EXCHANGE_SANDBOX    : 'true' | 'false'  (default: 'true')
"""

from __future__ import annotations

import os
from typing import Optional

from .base import OHLCV, MarketData, DataProvider

# ── timeframe mapping ─────────────────────────────────────────────────────────
# Our canonical timeframe strings → ccxt equivalents (they are the same for
# most exchanges, but the map makes it explicit and easy to extend).

_TF_MAP = {
    '1m': '1m', '3m': '3m', '5m': '5m', '15m': '15m', '30m': '30m',
    '1h': '1h', '2h': '2h', '4h': '4h', '6h': '6h', '8h': '8h', '12h': '12h',
    '1d': '1d', '3d': '3d', '1w': '1w', '1M': '1M',
}


class CryptoDataProvider(DataProvider):
    """
    Market data for cryptocurrency pairs.

    Connects to any CCXT-supported exchange and fetches OHLCV bars or
    live ticker prices using the unified CCXT API.

    Parameters
    ----------
    exchange_id : str   CCXT exchange ID (default: env EXCHANGE_ID or 'binance')
    api_key     : str   Exchange API key (default: env EXCHANGE_API_KEY)
    api_secret  : str   Exchange secret  (default: env EXCHANGE_API_SECRET)
    sandbox     : bool  Use sandbox/testnet (default: True)

    Usage
    -----
    >>> from tradekit.data import CryptoDataProvider
    >>> provider = CryptoDataProvider()
    >>> data = provider.fetch_ohlcv('BTC/USDT', timeframe='1d', limit=200)
    >>> print(data.latest_close)
    """

    def __init__(
        self,
        exchange_id: Optional[str] = None,
        api_key:     Optional[str] = None,
        api_secret:  Optional[str] = None,
        sandbox:     Optional[bool] = None,
    ):
        # ccxt is imported lazily so the package doesn't hard-require it at
        # import time — useful when only the stocks provider is needed.
        try:
            import ccxt
        except ImportError as e:
            raise ImportError(
                "ccxt is required for CryptoDataProvider. "
                "Install it with: pip install ccxt"
            ) from e

        eid     = exchange_id or os.getenv('EXCHANGE_ID', 'binance')
        key     = api_key     or os.getenv('EXCHANGE_API_KEY', '')
        secret  = api_secret  or os.getenv('EXCHANGE_API_SECRET', '')
        sbx     = sandbox if sandbox is not None \
                  else os.getenv('EXCHANGE_SANDBOX', 'true').lower() == 'true'

        exchange_class = getattr(ccxt, eid, None)
        if exchange_class is None:
            raise ValueError(
                f"Unknown ccxt exchange: '{eid}'. "
                f"See https://github.com/ccxt/ccxt for supported IDs."
            )

        # Build the exchange instance with credentials and rate-limiting.
        self._exchange = exchange_class({
            'apiKey':    key or None,
            'secret':    secret or None,
            'enableRateLimit': True,
        })

        # Enable sandbox/testnet mode if supported (not all exchanges have one).
        if sbx and hasattr(self._exchange, 'set_sandbox_mode'):
            try:
                self._exchange.set_sandbox_mode(True)
            except Exception:
                pass  # Not all exchanges have a sandbox

        self._exchange_id = eid

    # ── DataProvider interface ─────────────────────────────────────────────────

    def fetch_ohlcv(
        self,
        symbol:    str,
        timeframe: str = '1d',
        limit:     int = 200,
    ) -> MarketData:
        """
        Fetch up to *limit* OHLCV bars for *symbol* from the exchange.

        Parameters
        ----------
        symbol    : str  e.g. 'BTC/USDT', 'ETH/BTC'
        timeframe : str  e.g. '1d', '4h', '1h'
        limit     : int  Number of most-recent bars

        Returns
        -------
        MarketData with bars sorted oldest → newest.
        """
        # Map our canonical timeframe string to the ccxt equivalent.
        tf = _TF_MAP.get(timeframe, timeframe)

        # Each element in raw is [timestamp_ms, open, high, low, close, volume].
        raw = self._exchange.fetch_ohlcv(symbol, tf, limit=limit)

        bars = [
            OHLCV(
                timestamp = int(row[0]),
                open      = float(row[1]),
                high      = float(row[2]),
                low       = float(row[3]),
                close     = float(row[4]),
                volume    = float(row[5]),
            )
            for row in raw
        ]

        return MarketData(
            symbol     = symbol,
            asset_type = 'crypto',
            exchange   = self._exchange_id,
            timeframe  = timeframe,
            bars       = bars,
        )

    def get_latest_price(self, symbol: str) -> float:
        """Return the latest trade price for *symbol*."""
        ticker = self._exchange.fetch_ticker(symbol)
        return float(ticker['last'])

    def asset_type(self) -> str:
        return 'crypto'

    # ── extra helpers ──────────────────────────────────────────────────────────

    def list_symbols(self) -> list:
        """Return all available trading pairs on this exchange."""
        markets = self._exchange.load_markets()
        return sorted(markets.keys())

    def get_orderbook(self, symbol: str, depth: int = 10) -> dict:
        """Return top *depth* bids and asks."""
        ob = self._exchange.fetch_order_book(symbol, depth)
        return {
            'bids': ob['bids'][:depth],
            'asks': ob['asks'][:depth],
            'timestamp': ob.get('timestamp'),
        }
