"""
DataProviderFactory — auto-selects the right DataProvider from a symbol.

Crypto symbols contain '/'  →  CryptoDataProvider (CCXT)
Equity symbols do not       →  StockDataProvider  (yfinance / Alpaca)

Usage
-----
    from tradekit.data import get_provider

    # Auto-detect from symbol
    provider = get_provider('BTC/USDT')   # → CryptoDataProvider
    provider = get_provider('AAPL')       # → StockDataProvider

    # Or use the factory class directly
    factory  = DataProviderFactory()
    provider = factory.for_symbol('TSLA')
    data     = provider.fetch_ohlcv('TSLA', timeframe='1d', limit=200)
"""

from __future__ import annotations

from typing import Optional

from .base    import DataProvider, detect_asset_type
from .crypto  import CryptoDataProvider
from .stocks  import StockDataProvider


class DataProviderFactory:
    """
    Factory that creates (and caches) the appropriate DataProvider.

    Providers are lazily initialised — only created when first requested.
    Subsequent calls for the same asset class return the cached instance.

    Parameters
    ----------
    exchange_id    : str   ccxt exchange for crypto (default: env EXCHANGE_ID)
    alpaca_key     : str   Alpaca key for stocks    (default: env ALPACA_API_KEY)
    alpaca_secret  : str   Alpaca secret            (default: env ALPACA_SECRET_KEY)
    """

    def __init__(
        self,
        exchange_id:    Optional[str] = None,
        alpaca_key:     Optional[str] = None,
        alpaca_secret:  Optional[str] = None,
    ):
        self._exchange_id   = exchange_id
        self._alpaca_key    = alpaca_key
        self._alpaca_secret = alpaca_secret

        # Lazily initialised — only created when first needed
        self._crypto: Optional[CryptoDataProvider] = None
        self._stocks: Optional[StockDataProvider]  = None

    def for_symbol(self, symbol: str) -> DataProvider:
        """
        Return the correct DataProvider for *symbol*.

        Crypto symbols contain '/'; equity symbols do not.
        """
        asset = detect_asset_type(symbol)
        return self.crypto if asset == 'crypto' else self.stocks

    @property
    def crypto(self) -> CryptoDataProvider:
        """Lazily-created CryptoDataProvider instance."""
        if self._crypto is None:
            self._crypto = CryptoDataProvider(
                exchange_id = self._exchange_id,
            )
        return self._crypto

    @property
    def stocks(self) -> StockDataProvider:
        """Lazily-created StockDataProvider instance."""
        if self._stocks is None:
            self._stocks = StockDataProvider(
                alpaca_key    = self._alpaca_key,
                alpaca_secret = self._alpaca_secret,
            )
        return self._stocks


# ── module-level convenience function ────────────────────────────────────────

_default_factory: Optional[DataProviderFactory] = None


def get_provider(symbol: str) -> DataProvider:
    """
    Get the right DataProvider for *symbol* using the default factory.

    Creates a module-level singleton DataProviderFactory on first call.

    Examples
    --------
    >>> from tradekit.data import get_provider
    >>> provider = get_provider('BTC/USDT')
    >>> data     = provider.fetch_ohlcv('BTC/USDT', '1d', 200)

    >>> provider = get_provider('AAPL')
    >>> data     = provider.fetch_ohlcv('AAPL', '1d', 200)
    """
    global _default_factory
    if _default_factory is None:
        _default_factory = DataProviderFactory()
    return _default_factory.for_symbol(symbol)
