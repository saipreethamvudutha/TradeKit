"""
CryptoOrderExecutor — places and manages orders on cryptocurrency
exchanges via the CCXT unified library.

Environment variables
---------------------
EXCHANGE_ID         : ccxt exchange id  (default: 'binance')
EXCHANGE_API_KEY    : exchange API key  (REQUIRED for trading)
EXCHANGE_API_SECRET : exchange secret   (REQUIRED for trading)
EXCHANGE_SANDBOX    : 'true' | 'false'  (default: 'true')
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing   import List, Optional

from .base import Order, OrderResult, OrderExecutor, OrderStatus, OrderType


class CryptoOrderExecutor(OrderExecutor):
    """
    Execute orders on a cryptocurrency exchange via CCXT.

    Supports any of the 100+ exchanges in the CCXT library (Binance, Coinbase,
    Kraken, OKX, Bybit, etc.).  All order operations go through the unified
    CCXT interface so switching exchanges only requires changing EXCHANGE_ID.

    Parameters
    ----------
    exchange_id : str   ccxt exchange ID (default: env EXCHANGE_ID)
    api_key     : str   Exchange API key
    api_secret  : str   Exchange secret
    sandbox     : bool  Use sandbox/testnet (default: True)

    Usage
    -----
    >>> from tradekit.orders import CryptoOrderExecutor, Order, OrderSide
    >>> executor = CryptoOrderExecutor()
    >>> result   = executor.place_order(
    ...     Order(symbol='BTC/USDT', side=OrderSide.BUY, qty=0.01)
    ... )
    >>> print(result.status, result.filled_price)
    """

    def __init__(
        self,
        exchange_id: Optional[str] = None,
        api_key:     Optional[str] = None,
        api_secret:  Optional[str] = None,
        sandbox:     Optional[bool] = None,
    ):
        # ccxt is imported lazily so the package doesn't hard-require it
        try:
            import ccxt
        except ImportError as e:
            raise ImportError(
                "ccxt is required. Install: pip install ccxt"
            ) from e

        eid    = exchange_id or os.getenv('EXCHANGE_ID', 'binance')
        key    = api_key    or os.getenv('EXCHANGE_API_KEY', '')
        secret = api_secret or os.getenv('EXCHANGE_API_SECRET', '')
        sbx    = sandbox if sandbox is not None \
                 else os.getenv('EXCHANGE_SANDBOX', 'true').lower() == 'true'

        exchange_class = getattr(ccxt, eid, None)
        if exchange_class is None:
            raise ValueError(f"Unknown ccxt exchange: '{eid}'")

        # Build exchange instance with rate-limiting enabled to avoid bans.
        self._exchange = exchange_class({
            'apiKey':          key    or None,
            'secret':          secret or None,
            'enableRateLimit': True,
        })

        if sbx and hasattr(self._exchange, 'set_sandbox_mode'):
            try:
                self._exchange.set_sandbox_mode(True)
            except Exception:
                pass

        self._exchange_id = eid

    # ── OrderExecutor interface ───────────────────────────────────────────────

    def place_order(self, order: Order) -> OrderResult:
        """
        Submit *order* to the exchange.

        Market orders fill immediately at the best available price.
        Limit orders are placed in the order book.
        """
        if order.order_type == OrderType.MARKET:
            raw = self._exchange.create_market_order(
                symbol = order.symbol,
                side   = order.side.value,
                amount = order.qty,
                params = {'clientOrderId': order.client_id} if order.client_id else {},
            )
        else:
            raw = self._exchange.create_limit_order(
                symbol = order.symbol,
                side   = order.side.value,
                amount = order.qty,
                price  = order.price,
                params = {'clientOrderId': order.client_id} if order.client_id else {},
            )

        return self._parse_order(raw, order)

    def cancel_order(self, order_id: str, symbol: str) -> bool:
        """Cancel an open order. Returns True on success."""
        try:
            self._exchange.cancel_order(order_id, symbol)
            return True
        except Exception:
            return False

    def get_order_status(self, order_id: str, symbol: str) -> OrderResult:
        """Fetch current status of an order by exchange ID."""
        raw   = self._exchange.fetch_order(order_id, symbol)
        order = Order(
            symbol = symbol,
            side   = raw['side'],
            qty    = raw['amount'],
        )
        return self._parse_order(raw, order)

    def get_open_orders(self, symbol: Optional[str] = None) -> List[OrderResult]:
        """Return all open orders (optionally filtered by symbol)."""
        raws = self._exchange.fetch_open_orders(symbol)
        results = []
        for raw in raws:
            order = Order(symbol=raw['symbol'], side=raw['side'], qty=raw['amount'])
            results.append(self._parse_order(raw, order))
        return results

    def asset_type(self) -> str:
        return 'crypto'

    # ── private helpers ───────────────────────────────────────────────────────

    def _parse_order(self, raw: dict, order: Order) -> OrderResult:
        """Convert raw ccxt order dict → OrderResult."""
        status_map = {
            'open':      OrderStatus.PENDING,
            'closed':    OrderStatus.FILLED,
            'filled':    OrderStatus.FILLED,
            'partial':   OrderStatus.PARTIAL,
            'canceled':  OrderStatus.CANCELLED,
            'cancelled': OrderStatus.CANCELLED,
            'rejected':  OrderStatus.REJECTED,
        }
        status      = status_map.get(raw.get('status', ''), OrderStatus.PENDING)
        filled_qty  = float(raw.get('filled',  0) or 0)
        avg_price   = float(raw.get('average', 0) or raw.get('price', 0) or 0)
        fee_cost    = 0.0
        if raw.get('fee') and raw['fee'].get('cost') is not None:
            fee_cost = float(raw['fee']['cost'])

        ts = raw.get('datetime') or datetime.now(timezone.utc).isoformat()

        return OrderResult(
            order_id      = str(raw.get('id', '')),
            client_id     = order.client_id,
            symbol        = order.symbol,
            side          = order.side if isinstance(order.side, str) else order.side.value,
            status        = status,
            requested_qty = order.qty,
            filled_qty    = filled_qty,
            filled_price  = avg_price,
            commission    = fee_cost,
            timestamp     = ts,
            raw           = raw,
        )
