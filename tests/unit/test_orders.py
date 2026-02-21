"""
Tests for tradekit/orders — CryptoOrderExecutor, StockOrderExecutor,
OrderExecutorFactory, Order, OrderResult, OrderSide, OrderType, OrderStatus.

All external I/O (ccxt, requests/Alpaca) is mocked — no network calls are
made.  The suite is safe to run offline and in CI environments.

Mocking strategy
----------------
ccxt is not installed.  It is imported lazily inside CryptoOrderExecutor.__init__,
so we inject a fake module via patch.dict(sys.modules, {'ccxt': mock_ccxt})
around the constructor call only.  No module reload() is used.

Run:
    pytest tests/unit/test_orders.py -v
"""

from __future__ import annotations

import types
import unittest
from unittest.mock import MagicMock, patch


# ── helpers ───────────────────────────────────────────────────────────────────

def _make_mock_ccxt(exchange_inst):
    mock_ccxt = types.ModuleType('ccxt')
    mock_ccxt.binance = MagicMock(return_value=exchange_inst)
    return mock_ccxt


def _make_ccxt_order(
    status='closed', amount=1.0, filled=1.0, average=50_000.0,
    fee_cost=5.0, oid='ccxt-ord-1', side='buy',
) -> dict:
    return {
        'id':       oid,
        'status':   status,
        'symbol':   'BTC/USDT',
        'side':     side,
        'amount':   amount,
        'filled':   filled,
        'average':  average,
        'price':    average,
        'fee':      {'cost': fee_cost, 'currency': 'USDT'},
        'datetime': '2024-01-01T00:00:00Z',
    }


def _make_alpaca_order(
    status='filled', qty='10', filled_qty='10', filled_avg='150.00',
    oid='alp-ord-1', side='buy', symbol='AAPL',
) -> dict:
    return {
        'id':               oid,
        'client_order_id':  'cli-001',
        'symbol':           symbol,
        'side':             side,
        'status':           status,
        'qty':              qty,
        'filled_qty':       filled_qty,
        'filled_avg_price': filled_avg,
        'filled_at':        '2024-01-01T10:00:00Z',
        'created_at':       '2024-01-01T09:59:00Z',
    }


# ── Order / OrderResult / enums ───────────────────────────────────────────────

class TestOrderDataclasses(unittest.TestCase):

    def setUp(self):
        from tradekit.orders.base import Order, OrderResult, OrderSide, OrderType, OrderStatus
        self.Order       = Order
        self.OrderResult = OrderResult
        self.OrderSide   = OrderSide
        self.OrderType   = OrderType
        self.OrderStatus = OrderStatus

    def test_order_defaults(self):
        order = self.Order(symbol='BTC/USDT', side=self.OrderSide.BUY, qty=0.5)
        self.assertEqual(order.symbol,    'BTC/USDT')
        self.assertEqual(order.side,       self.OrderSide.BUY)
        self.assertEqual(order.qty,        0.5)
        self.assertEqual(order.order_type, self.OrderType.MARKET)
        self.assertIsNone(order.price)
        self.assertIsNone(order.client_id)

    def test_limit_order(self):
        order = self.Order(
            symbol='AAPL', side=self.OrderSide.SELL, qty=10,
            order_type=self.OrderType.LIMIT, price=195.0,
        )
        self.assertEqual(order.order_type, self.OrderType.LIMIT)
        self.assertEqual(order.price, 195.0)

    def test_limit_order_requires_price(self):
        """Creating a LIMIT order without a price should raise ValueError."""
        with self.assertRaises(ValueError):
            self.Order(
                symbol='AAPL', side=self.OrderSide.BUY, qty=5,
                order_type=self.OrderType.LIMIT,
                # price deliberately omitted
            )

    def test_negative_qty_raises(self):
        with self.assertRaises(ValueError):
            self.Order(symbol='AAPL', side=self.OrderSide.BUY, qty=-1)

    def test_zero_qty_raises(self):
        with self.assertRaises(ValueError):
            self.Order(symbol='AAPL', side=self.OrderSide.BUY, qty=0)

    def test_order_side_values(self):
        self.assertEqual(self.OrderSide.BUY.value,  'buy')
        self.assertEqual(self.OrderSide.SELL.value, 'sell')

    def test_order_type_values(self):
        self.assertEqual(self.OrderType.MARKET.value, 'market')
        self.assertEqual(self.OrderType.LIMIT.value,  'limit')

    def test_order_status_values(self):
        self.assertEqual(self.OrderStatus.PENDING.value,   'pending')
        self.assertEqual(self.OrderStatus.FILLED.value,    'filled')
        self.assertEqual(self.OrderStatus.PARTIAL.value,   'partial')
        self.assertEqual(self.OrderStatus.CANCELLED.value, 'cancelled')
        self.assertEqual(self.OrderStatus.REJECTED.value,  'rejected')

    def test_order_result_fields(self):
        result = self.OrderResult(
            order_id      = 'ord-1',
            client_id     = 'cli-1',
            symbol        = 'BTC/USDT',
            side          = 'buy',
            status        = self.OrderStatus.FILLED,
            requested_qty = 1.0,
            filled_qty    = 1.0,
            filled_price  = 50_000.0,
            commission    = 5.0,
            timestamp     = '2024-01-01T00:00:00Z',
            raw           = {},
        )
        self.assertEqual(result.order_id,     'ord-1')
        self.assertAlmostEqual(result.filled_price, 50_000.0)
        self.assertAlmostEqual(result.commission,   5.0)


# ── CryptoOrderExecutor ───────────────────────────────────────────────────────

class TestCryptoOrderExecutor(unittest.TestCase):
    """
    ccxt is imported lazily inside __init__, so we inject a mock module via
    patch.dict(sys.modules) around the constructor.  The resulting executor
    keeps a reference to the mock exchange, so subsequent calls work fine.
    """

    def _make_executor(self, exchange_mock=None):
        if exchange_mock is None:
            exchange_mock = MagicMock()

        mock_ccxt = _make_mock_ccxt(exchange_mock)

        from tradekit.orders.crypto import CryptoOrderExecutor
        with patch.dict('sys.modules', {'ccxt': mock_ccxt}):
            executor = CryptoOrderExecutor(
                exchange_id='binance',
                api_key='key',
                api_secret='secret',
                sandbox=False,
            )
        return executor, exchange_mock

    def test_place_market_order(self):
        raw = _make_ccxt_order(status='closed', filled=1.0, average=50_000.0)
        exchange_mock = MagicMock()
        exchange_mock.create_market_order.return_value = raw

        executor, ex = self._make_executor(exchange_mock)
        from tradekit.orders.base import Order, OrderSide
        order  = Order(symbol='BTC/USDT', side=OrderSide.BUY, qty=1.0)
        result = executor.place_order(order)

        ex.create_market_order.assert_called_once()
        self.assertEqual(result.order_id,   'ccxt-ord-1')
        self.assertAlmostEqual(result.filled_qty,   1.0)
        self.assertAlmostEqual(result.filled_price, 50_000.0)
        self.assertAlmostEqual(result.commission,   5.0)

    def test_place_limit_order(self):
        raw = _make_ccxt_order(status='open', filled=0.0, average=0.0)
        exchange_mock = MagicMock()
        exchange_mock.create_limit_order.return_value = raw

        executor, ex = self._make_executor(exchange_mock)
        from tradekit.orders.base import Order, OrderSide, OrderType, OrderStatus
        order = Order(
            symbol='BTC/USDT', side=OrderSide.BUY, qty=0.5,
            order_type=OrderType.LIMIT, price=48_000.0,
        )
        result = executor.place_order(order)

        ex.create_limit_order.assert_called_once()
        self.assertEqual(result.status, OrderStatus.PENDING)

    def test_cancel_order_success(self):
        exchange_mock = MagicMock()
        exchange_mock.cancel_order.return_value = {}
        executor, ex = self._make_executor(exchange_mock)
        ok = executor.cancel_order('ccxt-ord-1', 'BTC/USDT')
        self.assertTrue(ok)

    def test_cancel_order_failure(self):
        exchange_mock = MagicMock()
        exchange_mock.cancel_order.side_effect = Exception("order not found")
        executor, ex = self._make_executor(exchange_mock)
        ok = executor.cancel_order('bad-id', 'BTC/USDT')
        self.assertFalse(ok)

    def test_get_order_status(self):
        raw = _make_ccxt_order(status='filled', filled=1.0)
        exchange_mock = MagicMock()
        exchange_mock.fetch_order.return_value = raw

        executor, _ = self._make_executor(exchange_mock)
        result = executor.get_order_status('ccxt-ord-1', 'BTC/USDT')
        from tradekit.orders.base import OrderStatus
        self.assertEqual(result.status, OrderStatus.FILLED)

    def test_get_open_orders(self):
        raws = [
            _make_ccxt_order(status='open', oid='ord-a'),
            _make_ccxt_order(status='open', oid='ord-b'),
        ]
        exchange_mock = MagicMock()
        exchange_mock.fetch_open_orders.return_value = raws
        executor, _ = self._make_executor(exchange_mock)
        results = executor.get_open_orders('BTC/USDT')
        self.assertEqual(len(results), 2)

    def test_asset_type(self):
        executor, _ = self._make_executor()
        self.assertEqual(executor.asset_type(), 'crypto')

    def test_status_mapping(self):
        from tradekit.orders.base import Order, OrderSide, OrderStatus
        cases = {
            'open':      OrderStatus.PENDING,
            'closed':    OrderStatus.FILLED,
            'filled':    OrderStatus.FILLED,
            'partial':   OrderStatus.PARTIAL,
            'canceled':  OrderStatus.CANCELLED,
            'cancelled': OrderStatus.CANCELLED,
            'rejected':  OrderStatus.REJECTED,
        }
        executor, _ = self._make_executor()
        order = Order('BTC/USDT', OrderSide.BUY, 1.0)
        for ccxt_status, expected in cases.items():
            raw    = _make_ccxt_order(status=ccxt_status)
            result = executor._parse_order(raw, order)
            with self.subTest(ccxt_status=ccxt_status):
                self.assertEqual(result.status, expected)


# ── StockOrderExecutor ────────────────────────────────────────────────────────

class TestStockOrderExecutor(unittest.TestCase):
    """requests is installed so Alpaca HTTP calls are patched with patch()."""

    def _make_executor(self, paper=True):
        import tradekit.orders.stocks as m
        return m.StockOrderExecutor(
            api_key       = 'test_key',
            secret_key    = 'test_secret',
            paper_trading = paper,
        )

    def _mock_response(self, payload):
        mock_resp = MagicMock()
        mock_resp.json.return_value = payload
        mock_resp.raise_for_status = MagicMock()
        return mock_resp

    # ── place_order ───────────────────────────────────────────────────────────

    def test_place_market_order(self):
        raw      = _make_alpaca_order(status='filled', filled_qty='10', filled_avg='150.50')
        executor = self._make_executor()
        with patch('requests.post', return_value=self._mock_response(raw)):
            from tradekit.orders.base import Order, OrderSide
            result = executor.place_order(Order('AAPL', OrderSide.BUY, 10))

        self.assertEqual(result.order_id, 'alp-ord-1')
        self.assertAlmostEqual(result.filled_price, 150.50)
        self.assertAlmostEqual(result.filled_qty,   10.0)
        self.assertAlmostEqual(result.commission,   0.0)

    def test_place_limit_order(self):
        raw = _make_alpaca_order(status='new', filled_qty='0', filled_avg=None)
        executor = self._make_executor()
        with patch('requests.post', return_value=self._mock_response(raw)):
            from tradekit.orders.base import Order, OrderSide, OrderType, OrderStatus
            order  = Order('AAPL', OrderSide.BUY, 5, order_type=OrderType.LIMIT, price=148.0)
            result = executor.place_order(order)

        from tradekit.orders.base import OrderStatus
        self.assertEqual(result.status, OrderStatus.PENDING)

    # ── cancel_order ──────────────────────────────────────────────────────────

    def test_cancel_order_success(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 204
        executor = self._make_executor()
        with patch('requests.delete', return_value=mock_resp):
            ok = executor.cancel_order('alp-ord-1')
        self.assertTrue(ok)

    def test_cancel_order_failure(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        executor = self._make_executor()
        with patch('requests.delete', return_value=mock_resp):
            ok = executor.cancel_order('bad-id')
        self.assertFalse(ok)

    # ── get_order_status ──────────────────────────────────────────────────────

    def test_get_order_status_filled(self):
        raw      = _make_alpaca_order(status='filled', filled_qty='10')
        executor = self._make_executor()
        with patch('requests.get', return_value=self._mock_response(raw)):
            result = executor.get_order_status('alp-ord-1')
        from tradekit.orders.base import OrderStatus
        self.assertEqual(result.status, OrderStatus.FILLED)

    # ── get_open_orders ───────────────────────────────────────────────────────

    def test_get_open_orders(self):
        raws = [
            _make_alpaca_order(oid='ord-a', status='new'),
            _make_alpaca_order(oid='ord-b', status='new'),
        ]
        executor = self._make_executor()
        with patch('requests.get', return_value=self._mock_response(raws)):
            results = executor.get_open_orders()
        self.assertEqual(len(results), 2)

    def test_get_open_orders_filtered_by_symbol(self):
        raws     = [_make_alpaca_order(oid='ord-a', symbol='AAPL')]
        executor = self._make_executor()
        with patch('requests.get', return_value=self._mock_response(raws)) as mock_get:
            executor.get_open_orders(symbol='AAPL')
            call_params = mock_get.call_args[1]['params']
            self.assertEqual(call_params.get('symbols'), 'AAPL')

    # ── asset_type & URL selection ────────────────────────────────────────────

    def test_asset_type(self):
        self.assertEqual(self._make_executor().asset_type(), 'equity')

    def test_paper_trading_url(self):
        self.assertIn('paper-api', self._make_executor(paper=True)._base_url)

    def test_live_trading_url(self):
        self.assertNotIn('paper-api', self._make_executor(paper=False)._base_url)

    # ── status mapping ────────────────────────────────────────────────────────

    def test_alpaca_status_mapping(self):
        from tradekit.orders.base import Order, OrderSide, OrderStatus
        executor = self._make_executor()
        order    = Order('AAPL', OrderSide.BUY, 10)
        cases    = {
            'new':              OrderStatus.PENDING,
            'partially_filled': OrderStatus.PARTIAL,
            'filled':           OrderStatus.FILLED,
            'canceled':         OrderStatus.CANCELLED,
            'expired':          OrderStatus.CANCELLED,
            'rejected':         OrderStatus.REJECTED,
            'accepted':         OrderStatus.PENDING,
        }
        for alpaca_status, expected in cases.items():
            raw    = _make_alpaca_order(status=alpaca_status)
            result = executor._parse_order(raw, order)
            with self.subTest(alpaca_status=alpaca_status):
                self.assertEqual(result.status, expected)

    # ── missing credentials ───────────────────────────────────────────────────

    def test_missing_credentials_raises(self):
        import tradekit.orders.stocks as m
        with self.assertRaises(ValueError):
            m.StockOrderExecutor(api_key='', secret_key='', paper_trading=True)


# ── OrderExecutorFactory ──────────────────────────────────────────────────────

class TestOrderExecutorFactory(unittest.TestCase):
    """
    Factory tests.  ccxt is not installed, so we pre-inject a mock module
    via patch.dict(sys.modules) for tests that exercise the crypto path.
    Alpaca credentials are provided via patching os.environ.
    """

    def _ccxt_patch(self):
        return patch.dict('sys.modules', {'ccxt': _make_mock_ccxt(MagicMock())})

    def _alpaca_env_patch(self):
        return patch.dict('os.environ', {
            'ALPACA_API_KEY':    'test_key',
            'ALPACA_SECRET_KEY': 'test_secret',
        })

    def test_for_crypto_symbol(self):
        from tradekit.orders.factory import OrderExecutorFactory
        from tradekit.orders.crypto  import CryptoOrderExecutor
        with self._ccxt_patch():
            factory  = OrderExecutorFactory(exchange_id='binance')
            executor = factory.for_symbol('BTC/USDT')
        self.assertIsInstance(executor, CryptoOrderExecutor)

    def test_for_equity_symbol(self):
        from tradekit.orders.factory import OrderExecutorFactory
        from tradekit.orders.stocks  import StockOrderExecutor
        with self._alpaca_env_patch():
            factory  = OrderExecutorFactory()
            executor = factory.for_symbol('AAPL')
        self.assertIsInstance(executor, StockOrderExecutor)

    def test_crypto_executor_cached(self):
        from tradekit.orders.factory import OrderExecutorFactory
        with self._ccxt_patch():
            factory = OrderExecutorFactory(exchange_id='binance')
            e1 = factory.for_symbol('BTC/USDT')
            e2 = factory.for_symbol('ETH/USDT')
        self.assertIs(e1, e2)

    def test_stocks_executor_cached(self):
        from tradekit.orders.factory import OrderExecutorFactory
        with self._alpaca_env_patch():
            factory = OrderExecutorFactory()
            e1 = factory.for_symbol('AAPL')
            e2 = factory.for_symbol('TSLA')
        self.assertIs(e1, e2)


if __name__ == '__main__':
    unittest.main()
