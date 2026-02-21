"""
StockOrderExecutor — places and manages orders for US equities
via the Alpaca Markets Trading API.

Alpaca supports:
  • Paper trading (fake money, for testing) — free account
  • Live trading (real money) — requires funded account + approval

Paper trading base URL : https://paper-api.alpaca.markets
Live trading base URL  : https://api.alpaca.markets

Sign up for a free account at: https://alpaca.markets

Environment variables
---------------------
ALPACA_API_KEY       : Alpaca key ID
ALPACA_SECRET_KEY    : Alpaca secret key
ALPACA_PAPER_TRADING : 'true' | 'false'  (default: 'true')

Supported order types
---------------------
market  — fills immediately at best available price
limit   — placed in book at your specified price

Supported assets
----------------
US equities traded on NYSE and NASDAQ (AAPL, TSLA, NVDA, MSFT, etc.)
Fractional shares are supported for most large-cap stocks.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing   import List, Optional

from .base import Order, OrderResult, OrderExecutor, OrderStatus, OrderType

_PAPER_URL = 'https://paper-api.alpaca.markets/v2'
_LIVE_URL  = 'https://api.alpaca.markets/v2'


class StockOrderExecutor(OrderExecutor):
    """
    Execute orders on US equity markets via Alpaca.

    Defaults to paper trading (safe, free, no real money).
    Switch to live trading by setting ALPACA_PAPER_TRADING=false.

    Parameters
    ----------
    api_key       : str   Alpaca key ID         (default: env ALPACA_API_KEY)
    secret_key    : str   Alpaca secret key     (default: env ALPACA_SECRET_KEY)
    paper_trading : bool  Use paper API          (default: True)

    Usage
    -----
    >>> from tradekit.orders import StockOrderExecutor, Order, OrderSide
    >>> executor = StockOrderExecutor()   # defaults to paper trading
    >>> result   = executor.place_order(
    ...     Order(symbol='AAPL', side=OrderSide.BUY, qty=10)
    ... )
    >>> print(result.status, result.filled_price)
    """

    def __init__(
        self,
        api_key:       Optional[str]  = None,
        secret_key:    Optional[str]  = None,
        paper_trading: Optional[bool] = None,
    ):
        try:
            import requests
            self._requests = requests
        except ImportError as e:
            raise ImportError("requests is required. Install: pip install requests") from e

        self._api_key    = api_key    or os.getenv('ALPACA_API_KEY', '')
        self._secret_key = secret_key or os.getenv('ALPACA_SECRET_KEY', '')

        is_paper = paper_trading if paper_trading is not None \
                   else os.getenv('ALPACA_PAPER_TRADING', 'true').lower() == 'true'

        self._base_url = _PAPER_URL if is_paper else _LIVE_URL
        self._is_paper = is_paper

        if not self._api_key or not self._secret_key:
            raise ValueError(
                "Alpaca API credentials are required. "
                "Set ALPACA_API_KEY and ALPACA_SECRET_KEY in your .env file. "
                "Get a free account at https://alpaca.markets"
            )

    # ── OrderExecutor interface ───────────────────────────────────────────────

    def place_order(self, order: Order) -> OrderResult:
        """
        Submit *order* to Alpaca.

        For market orders the order is filled immediately during market hours.
        For limit orders it rests in the book until filled or cancelled.
        """
        payload: dict = {
            'symbol':        order.symbol,
            'side':          order.side.value,
            'qty':           str(order.qty),
            'type':          order.order_type.value,
            'time_in_force': 'day',           # good-for-day
        }

        if order.client_id:
            payload['client_order_id'] = order.client_id

        if order.order_type == OrderType.LIMIT:
            payload['limit_price'] = str(order.price)

        raw = self._post('/orders', payload)
        return self._parse_order(raw, order)

    def cancel_order(self, order_id: str, symbol: str = '') -> bool:
        """Cancel an open order by its Alpaca order ID."""
        resp = self._requests.delete(
            f"{self._base_url}/orders/{order_id}",
            headers = self._headers(),
            timeout = 10,
        )
        return resp.status_code in (200, 204)

    def get_order_status(self, order_id: str, symbol: str = '') -> OrderResult:
        """Fetch the current status of an order."""
        raw = self._get(f'/orders/{order_id}')
        qty = float(raw.get('qty', 0) or 0)
        # Reconstruct a minimal Order for the parser
        order = Order(
            symbol = raw.get('symbol', symbol),
            side   = raw.get('side', 'buy'),
            qty    = qty,
        )
        return self._parse_order(raw, order)

    def get_open_orders(self, symbol: Optional[str] = None) -> List[OrderResult]:
        """Return all open orders (optionally filtered by symbol)."""
        params = {'status': 'open'}
        if symbol:
            params['symbols'] = symbol
        raw_list = self._get('/orders', params=params)
        results  = []
        for raw in (raw_list if isinstance(raw_list, list) else []):
            qty   = float(raw.get('qty', 0) or 0)
            order = Order(symbol=raw.get('symbol',''), side=raw.get('side','buy'), qty=qty)
            results.append(self._parse_order(raw, order))
        return results

    def asset_type(self) -> str:
        return 'equity'

    # ── private helpers ───────────────────────────────────────────────────────

    def _headers(self) -> dict:
        return {
            'APCA-API-KEY-ID':     self._api_key,
            'APCA-API-SECRET-KEY': self._secret_key,
            'Content-Type':        'application/json',
        }

    def _post(self, path: str, payload: dict) -> dict:
        resp = self._requests.post(
            f"{self._base_url}{path}",
            json    = payload,
            headers = self._headers(),
            timeout = 15,
        )
        resp.raise_for_status()
        return resp.json()

    def _get(self, path: str, params: Optional[dict] = None) -> object:
        resp = self._requests.get(
            f"{self._base_url}{path}",
            params  = params or {},
            headers = self._headers(),
            timeout = 15,
        )
        resp.raise_for_status()
        return resp.json()

    def _parse_order(self, raw: dict, order: Order) -> OrderResult:
        """Convert Alpaca order dict → OrderResult."""
        alpaca_to_status = {
            'new':              OrderStatus.PENDING,
            'partially_filled': OrderStatus.PARTIAL,
            'filled':           OrderStatus.FILLED,
            'done_for_day':     OrderStatus.CANCELLED,
            'canceled':         OrderStatus.CANCELLED,
            'expired':          OrderStatus.CANCELLED,
            'replaced':         OrderStatus.CANCELLED,
            'pending_cancel':   OrderStatus.PENDING,
            'pending_replace':  OrderStatus.PENDING,
            'held':             OrderStatus.PENDING,
            'accepted':         OrderStatus.PENDING,
            'rejected':         OrderStatus.REJECTED,
        }

        status      = alpaca_to_status.get(raw.get('status', ''), OrderStatus.PENDING)
        filled_qty  = float(raw.get('filled_qty', 0) or 0)
        filled_avg  = float(raw.get('filled_avg_price', 0) or 0)
        ts          = raw.get('filled_at') or raw.get('created_at') \
                      or datetime.now(timezone.utc).isoformat()

        # Alpaca charges $0 commission for US stocks (zero-commission broker).
        commission  = 0.0

        return OrderResult(
            order_id      = str(raw.get('id', '')),
            client_id     = raw.get('client_order_id') or order.client_id,
            symbol        = raw.get('symbol', order.symbol),
            side          = raw.get('side', order.side if isinstance(order.side, str)
                                    else order.side.value),
            status        = status,
            requested_qty = order.qty,
            filled_qty    = filled_qty,
            filled_price  = filled_avg,
            commission    = commission,
            timestamp     = ts,
            raw           = raw,
        )
