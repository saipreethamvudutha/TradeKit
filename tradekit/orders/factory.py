"""
OrderExecutorFactory — auto-selects the right OrderExecutor from a symbol.

Crypto symbols contain '/'  →  CryptoOrderExecutor (CCXT)
Equity symbols do not       →  StockOrderExecutor  (Alpaca)

Usage
-----
    from tradekit.orders import get_executor, Order, OrderSide

    executor = get_executor('BTC/USDT')    # → CryptoOrderExecutor
    executor = get_executor('AAPL')        # → StockOrderExecutor

    result = executor.place_order(
        Order(symbol='AAPL', side=OrderSide.BUY, qty=10)
    )
"""

from __future__ import annotations

from typing import Optional

from .base    import OrderExecutor
from .crypto  import CryptoOrderExecutor
from .stocks  import StockOrderExecutor
from tradekit.data.base import detect_asset_type


class OrderExecutorFactory:
    """
    Factory that creates (and caches) the appropriate OrderExecutor.

    Executors are lazily initialised — only created when first requested.
    Subsequent calls for the same asset class return the cached instance.

    Parameters
    ----------
    exchange_id    : str   ccxt exchange for crypto
    alpaca_key     : str   Alpaca key for US stocks
    alpaca_secret  : str   Alpaca secret
    paper_trading  : bool  Use paper APIs (default: True)
    """

    def __init__(
        self,
        exchange_id:    Optional[str]  = None,
        alpaca_key:     Optional[str]  = None,
        alpaca_secret:  Optional[str]  = None,
        paper_trading:  Optional[bool] = None,
    ):
        self._exchange_id   = exchange_id
        self._alpaca_key    = alpaca_key
        self._alpaca_secret = alpaca_secret
        self._paper_trading = paper_trading

        # Lazily initialised
        self._crypto: Optional[CryptoOrderExecutor] = None
        self._stocks: Optional[StockOrderExecutor]  = None

    def for_symbol(self, symbol: str) -> OrderExecutor:
        """Return the correct OrderExecutor for *symbol*."""
        asset = detect_asset_type(symbol)
        return self.crypto if asset == 'crypto' else self.stocks

    @property
    def crypto(self) -> CryptoOrderExecutor:
        """Lazily-created CryptoOrderExecutor instance."""
        if self._crypto is None:
            self._crypto = CryptoOrderExecutor(
                exchange_id = self._exchange_id,
            )
        return self._crypto

    @property
    def stocks(self) -> StockOrderExecutor:
        """Lazily-created StockOrderExecutor instance."""
        if self._stocks is None:
            self._stocks = StockOrderExecutor(
                api_key       = self._alpaca_key,
                secret_key    = self._alpaca_secret,
                paper_trading = self._paper_trading,
            )
        return self._stocks


# ── module-level convenience ──────────────────────────────────────────────────

_default_factory: Optional[OrderExecutorFactory] = None


def get_executor(symbol: str) -> OrderExecutor:
    """
    Get the right OrderExecutor for *symbol* using the default factory.

    Creates a module-level singleton OrderExecutorFactory on first call.

    Examples
    --------
    >>> from tradekit.orders import get_executor, Order, OrderSide
    >>> executor = get_executor('BTC/USDT')
    >>> result   = executor.place_order(Order(...))
    """
    global _default_factory
    if _default_factory is None:
        _default_factory = OrderExecutorFactory()
    return _default_factory.for_symbol(symbol)
