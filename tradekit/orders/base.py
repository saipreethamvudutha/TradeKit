"""
Base types for the TradeKit order execution layer.

Classes
-------
Order        — a trade instruction (symbol, side, qty, type, price)
OrderResult  — the exchange's response to a submitted order
OrderExecutor — abstract interface both executors implement

Enums
-----
OrderSide   — BUY | SELL
OrderType   — MARKET | LIMIT
OrderStatus — PENDING | FILLED | PARTIAL | CANCELLED | REJECTED
"""

from __future__ import annotations

from abc         import ABC, abstractmethod
from dataclasses import dataclass
from enum        import Enum
from typing      import Optional


class OrderSide(str, Enum):
    """Direction of a trade."""
    BUY  = 'buy'
    SELL = 'sell'


class OrderType(str, Enum):
    """Execution style of an order."""
    MARKET = 'market'
    LIMIT  = 'limit'


class OrderStatus(str, Enum):
    """Lifecycle status of an order."""
    PENDING   = 'pending'
    FILLED    = 'filled'
    PARTIAL   = 'partial'
    CANCELLED = 'cancelled'
    REJECTED  = 'rejected'


@dataclass
class Order:
    """
    A trade instruction passed to the executor.

    Attributes
    ----------
    symbol     : str           Ticker ('BTC/USDT' or 'AAPL')
    side       : OrderSide     'buy' or 'sell'
    qty        : float         Number of units (BTC, shares)
    order_type : OrderType     'market' (default) or 'limit'
    price      : float | None  Limit price (required for LIMIT orders)
    client_id  : str | None    Optional client-side order reference
    """

    symbol:     str
    side:       OrderSide
    qty:        float
    order_type: OrderType      = OrderType.MARKET
    price:      Optional[float] = None
    client_id:  Optional[str]  = None

    def __post_init__(self):
        # Enforce that limit orders always have a price
        if self.order_type == OrderType.LIMIT and self.price is None:
            raise ValueError('price is required for LIMIT orders')
        # Enforce positive quantity
        if self.qty <= 0:
            raise ValueError(f'qty must be positive, got {self.qty}')


@dataclass
class OrderResult:
    """
    The exchange's response to a submitted order.

    Attributes
    ----------
    order_id     : str         Exchange-assigned order ID
    client_id    : str | None  Echoed client_id if supplied
    symbol       : str         Ticker
    side         : str         'buy' | 'sell'
    status       : OrderStatus Filled / pending / etc.
    requested_qty: float       Quantity originally requested
    filled_qty   : float       Quantity actually filled
    filled_price : float       Average fill price (0 if unfilled)
    commission   : float       Estimated trading fee in quote currency
    timestamp    : str         ISO-8601 UTC fill time
    raw          : dict        Full raw response from exchange (for debugging)
    """

    order_id:      str
    client_id:     Optional[str]
    symbol:        str
    side:          str
    status:        OrderStatus
    requested_qty: float
    filled_qty:    float
    filled_price:  float
    commission:    float
    timestamp:     str
    raw:           dict


class OrderExecutor(ABC):
    """
    Uniform interface for order execution — implemented by
    CryptoOrderExecutor (CCXT) and StockOrderExecutor (Alpaca).

    Both executors expose the same four methods so callers never need to
    know which backend is being used.
    """

    @abstractmethod
    def place_order(self, order: Order) -> OrderResult:
        """Submit *order* to the exchange and return the result."""

    @abstractmethod
    def cancel_order(self, order_id: str, symbol: str) -> bool:
        """Cancel an open order. Returns True if successfully cancelled."""

    @abstractmethod
    def get_order_status(self, order_id: str, symbol: str) -> OrderResult:
        """Fetch current status of an order by its exchange ID."""

    @abstractmethod
    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """Return a list of OrderResult for all open orders."""

    @abstractmethod
    def asset_type(self) -> str:
        """Return 'crypto' or 'equity'."""
