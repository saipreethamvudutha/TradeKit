"""
Tests for tradekit/data — CryptoDataProvider, StockDataProvider,
DataProviderFactory, OHLCV, MarketData, and detect_asset_type.

All external I/O (ccxt, yfinance, requests) is mocked — no network calls
are made.  The suite is safe to run offline and in CI environments.

Mocking strategy
----------------
ccxt and yfinance are imported lazily (inside __init__ / _fetch_yfinance),
so we inject fake module objects via patch.dict(sys.modules, ...) around the
instantiation/call site.  No module reload() is needed — that would create
new class objects and break isinstance checks in factory tests.

Run:
    pytest tests/unit/test_data.py -v
"""

from __future__ import annotations

import sys
import types
import unittest
from unittest.mock import MagicMock, patch


# ── helpers ───────────────────────────────────────────────────────────────────

def _make_ccxt_bar(ts_ms: int, o=100.0, h=110.0, lo=90.0, c=105.0, v=1000.0):
    """Return a ccxt-style OHLCV list: [timestamp_ms, o, h, l, c, v]."""
    return [ts_ms, o, h, lo, c, v]


def _make_yf_row(close=150.0, open_=148.0, high=152.0, low=147.0, volume=5_000_000):
    """Return a dict that mimics a yfinance DataFrame row."""
    return {'Open': open_, 'High': high, 'Low': low, 'Close': close, 'Volume': volume}


def _make_mock_ccxt(exchange_inst):
    """Build a fake 'ccxt' module whose .binance attribute returns *exchange_inst*."""
    mock_ccxt = types.ModuleType('ccxt')
    mock_ccxt.binance = MagicMock(return_value=exchange_inst)
    return mock_ccxt


def _make_mock_yf(mock_ticker):
    """Build a fake 'yfinance' module whose .Ticker() returns *mock_ticker*."""
    mock_yf = MagicMock()
    mock_yf.Ticker.return_value = mock_ticker
    return mock_yf


# ── OHLCV ─────────────────────────────────────────────────────────────────────

class TestOHLCV(unittest.TestCase):

    def setUp(self):
        from tradekit.data.base import OHLCV
        self.OHLCV = OHLCV

    def test_fields(self):
        bar = self.OHLCV(1_000_000, 100.0, 110.0, 90.0, 105.0, 500.0)
        self.assertEqual(bar.timestamp, 1_000_000)
        self.assertEqual(bar.open,   100.0)
        self.assertEqual(bar.high,   110.0)
        self.assertEqual(bar.low,    90.0)
        self.assertEqual(bar.close,  105.0)
        self.assertEqual(bar.volume, 500.0)

    def test_to_list(self):
        bar = self.OHLCV(1, 2.0, 3.0, 4.0, 5.0, 6.0)
        self.assertEqual(bar.to_list(), [1, 2.0, 3.0, 4.0, 5.0, 6.0])


# ── MarketData ────────────────────────────────────────────────────────────────

class TestMarketData(unittest.TestCase):

    def setUp(self):
        from tradekit.data.base import OHLCV, MarketData
        self.bars = [
            OHLCV(1000, 10.0, 12.0, 9.0,  11.0, 100.0),
            OHLCV(2000, 11.0, 13.0, 10.0, 12.0, 200.0),
            OHLCV(3000, 12.0, 14.0, 11.0, 13.0, 300.0),
        ]
        self.md = MarketData(
            symbol='BTC/USDT', asset_type='crypto',
            exchange='binance', timeframe='1d', bars=self.bars,
        )

    def test_len(self):
        self.assertEqual(len(self.md), 3)

    def test_closes(self):
        self.assertEqual(self.md.closes, [11.0, 12.0, 13.0])

    def test_opens(self):
        self.assertEqual(self.md.opens, [10.0, 11.0, 12.0])

    def test_highs(self):
        self.assertEqual(self.md.highs, [12.0, 13.0, 14.0])

    def test_lows(self):
        self.assertEqual(self.md.lows, [9.0, 10.0, 11.0])

    def test_volumes(self):
        self.assertEqual(self.md.volumes, [100.0, 200.0, 300.0])

    def test_timestamps(self):
        self.assertEqual(self.md.timestamps, [1000, 2000, 3000])

    def test_latest_close(self):
        self.assertEqual(self.md.latest_close, 13.0)

    def test_latest_bar(self):
        self.assertIs(self.md.latest_bar, self.bars[-1])

    def test_empty_market_data(self):
        from tradekit.data.base import MarketData
        md = MarketData('AAPL', 'equity', 'US', '1d')
        self.assertIsNone(md.latest_close)
        self.assertIsNone(md.latest_bar)
        self.assertEqual(len(md), 0)


# ── detect_asset_type ─────────────────────────────────────────────────────────

class TestDetectAssetType(unittest.TestCase):

    def setUp(self):
        from tradekit.data.base import detect_asset_type
        self.detect = detect_asset_type

    def test_crypto_symbols(self):
        for sym in ('BTC/USDT', 'ETH/BTC', 'SOL/USDT', 'BNB/ETH'):
            with self.subTest(sym=sym):
                self.assertEqual(self.detect(sym), 'crypto')

    def test_equity_symbols(self):
        for sym in ('AAPL', 'TSLA', 'NVDA', 'RELIANCE.NS', '^GSPC'):
            with self.subTest(sym=sym):
                self.assertEqual(self.detect(sym), 'equity')


# ── CryptoDataProvider ────────────────────────────────────────────────────────

class TestCryptoDataProvider(unittest.TestCase):
    """
    Tests for CryptoDataProvider.

    ccxt is imported lazily inside __init__, so we inject a fake module via
    patch.dict(sys.modules) around the CryptoDataProvider() constructor call.
    The resulting provider still holds a reference to the mock exchange
    instance, so subsequent method calls work outside the patch context.
    """

    def _make_provider(self, raw_bars=None, ticker_last=50_000.0):
        """Return a CryptoDataProvider backed by a mock ccxt exchange."""
        if raw_bars is None:
            raw_bars = [_make_ccxt_bar(i * 1000, c=float(i + 1)) for i in range(5)]

        mock_exchange_inst = MagicMock()
        mock_exchange_inst.fetch_ohlcv.return_value = raw_bars
        mock_exchange_inst.fetch_ticker.return_value = {'last': ticker_last}

        mock_ccxt = _make_mock_ccxt(mock_exchange_inst)

        from tradekit.data.crypto import CryptoDataProvider
        with patch.dict('sys.modules', {'ccxt': mock_ccxt}):
            provider = CryptoDataProvider(
                exchange_id='binance',
                api_key='key',
                api_secret='secret',
                sandbox=False,
            )
        return provider, mock_exchange_inst

    def test_fetch_ohlcv_returns_market_data(self):
        provider, _ = self._make_provider()
        data = provider.fetch_ohlcv('BTC/USDT', '1d', 5)
        self.assertEqual(data.symbol,     'BTC/USDT')
        self.assertEqual(data.asset_type, 'crypto')
        self.assertEqual(data.timeframe,  '1d')
        self.assertEqual(len(data.bars),  5)

    def test_fetch_ohlcv_bar_values(self):
        raw = [_make_ccxt_bar(1000, o=100.0, h=110.0, lo=90.0, c=105.0, v=999.0)]
        provider, _ = self._make_provider(raw_bars=raw)
        data = provider.fetch_ohlcv('BTC/USDT', '1d', 1)
        bar = data.bars[0]
        self.assertEqual(bar.timestamp, 1000)
        self.assertAlmostEqual(bar.open,   100.0)
        self.assertAlmostEqual(bar.high,   110.0)
        self.assertAlmostEqual(bar.low,    90.0)
        self.assertAlmostEqual(bar.close,  105.0)
        self.assertAlmostEqual(bar.volume, 999.0)

    def test_get_latest_price(self):
        provider, _ = self._make_provider(ticker_last=42_000.0)
        price = provider.get_latest_price('BTC/USDT')
        self.assertAlmostEqual(price, 42_000.0)

    def test_asset_type(self):
        provider, _ = self._make_provider()
        self.assertEqual(provider.asset_type(), 'crypto')

    def test_limit_respected(self):
        raw_bars = [_make_ccxt_bar(i * 1000) for i in range(10)]
        provider, mock_ex = self._make_provider(raw_bars=raw_bars)
        provider.fetch_ohlcv('BTC/USDT', '1d', 10)
        mock_ex.fetch_ohlcv.assert_called_once()

    def test_missing_ccxt_raises_import_error(self):
        """ImportError is raised when ccxt is not available."""
        from tradekit.data.crypto import CryptoDataProvider
        with patch.dict('sys.modules', {'ccxt': None}):
            with self.assertRaises(ImportError):
                CryptoDataProvider()


# ── StockDataProvider ─────────────────────────────────────────────────────────

class TestStockDataProvider(unittest.TestCase):
    """
    Tests for StockDataProvider.

    yfinance is imported lazily inside _fetch_yfinance(), so we inject a fake
    module via patch.dict(sys.modules, {'yfinance': mock_yf}) around the
    fetch call.  requests is installed, so it is patched with patch() directly.
    """

    def _make_alpaca_provider(self):
        import tradekit.data.stocks as m
        return m.StockDataProvider(alpaca_key='test_key', alpaca_secret='test_secret')

    def _make_yf_provider(self):
        import tradekit.data.stocks as m
        return m.StockDataProvider(alpaca_key='', alpaca_secret='')

    # ── yfinance path ─────────────────────────────────────────────────────────

    def test_fetch_ohlcv_via_yfinance(self):
        import pandas as pd
        rows = [_make_yf_row(close=float(150 + i)) for i in range(5)]
        timestamps = pd.date_range('2024-01-01', periods=5, freq='D', tz='UTC')
        df = pd.DataFrame(rows, index=timestamps)

        mock_ticker = MagicMock()
        mock_ticker.history.return_value = df
        mock_yf = _make_mock_yf(mock_ticker)

        provider = self._make_yf_provider()
        with patch.dict('sys.modules', {'yfinance': mock_yf}):
            data = provider.fetch_ohlcv('AAPL', '1d', 5)

        self.assertEqual(data.symbol,     'AAPL')
        self.assertEqual(data.asset_type, 'equity')
        self.assertEqual(len(data.bars),  5)
        self.assertAlmostEqual(data.bars[-1].close, 154.0)

    def test_yfinance_empty_df_raises(self):
        import pandas as pd
        mock_ticker = MagicMock()
        mock_ticker.history.return_value = pd.DataFrame()
        mock_yf = _make_mock_yf(mock_ticker)

        provider = self._make_yf_provider()
        with patch.dict('sys.modules', {'yfinance': mock_yf}):
            with self.assertRaises(ValueError):
                provider.fetch_ohlcv('INVALID_SYM', '1d', 5)

    # ── Alpaca path ───────────────────────────────────────────────────────────

    def test_fetch_ohlcv_via_alpaca(self):
        bars_payload = [
            {'t': '2024-01-01T00:00:00Z', 'o': 100.0, 'h': 105.0,
             'l': 99.0, 'c': 103.0, 'v': 1_000_000},
            {'t': '2024-01-02T00:00:00Z', 'o': 103.0, 'h': 108.0,
             'l': 102.0, 'c': 107.0, 'v': 1_200_000},
        ]
        mock_resp = MagicMock()
        mock_resp.json.return_value = {'bars': bars_payload}
        mock_resp.raise_for_status = MagicMock()

        provider = self._make_alpaca_provider()
        with patch('requests.get', return_value=mock_resp):
            data = provider.fetch_ohlcv('AAPL', '1d', 2)

        self.assertEqual(data.symbol,   'AAPL')
        self.assertEqual(data.exchange, 'alpaca')
        self.assertEqual(len(data.bars), 2)
        self.assertAlmostEqual(data.bars[0].close, 103.0)
        self.assertAlmostEqual(data.bars[1].close, 107.0)

    def test_alpaca_fallback_to_yfinance_on_error(self):
        """If Alpaca raises, yfinance fallback should be used."""
        import pandas as pd
        rows = [_make_yf_row(close=200.0)]
        timestamps = pd.date_range('2024-01-01', periods=1, freq='D', tz='UTC')
        df = pd.DataFrame(rows, index=timestamps)

        mock_ticker = MagicMock()
        mock_ticker.history.return_value = df
        mock_yf = _make_mock_yf(mock_ticker)

        provider = self._make_alpaca_provider()
        with patch('requests.get', side_effect=Exception("Alpaca down")):
            with patch.dict('sys.modules', {'yfinance': mock_yf}):
                data = provider.fetch_ohlcv('AAPL', '1d', 1)

        self.assertEqual(data.exchange, 'US')  # came from yfinance path

    def test_get_latest_price(self):
        import pandas as pd
        rows = [_make_yf_row(close=175.5)]
        timestamps = pd.date_range('2024-01-01', periods=1, freq='D', tz='UTC')
        df = pd.DataFrame(rows, index=timestamps)

        mock_ticker = MagicMock()
        mock_ticker.history.return_value = df
        mock_yf = _make_mock_yf(mock_ticker)

        provider = self._make_yf_provider()
        with patch.dict('sys.modules', {'yfinance': mock_yf}):
            price = provider.get_latest_price('AAPL')

        self.assertAlmostEqual(price, 175.5)

    def test_asset_type(self):
        provider = self._make_yf_provider()
        self.assertEqual(provider.asset_type(), 'equity')

    # ── exchange inference ────────────────────────────────────────────────────

    def test_infer_exchange_us(self):
        from tradekit.data.stocks import _infer_exchange
        self.assertEqual(_infer_exchange('AAPL'),        'US')
        self.assertEqual(_infer_exchange('TSLA'),        'US')

    def test_infer_exchange_nse(self):
        from tradekit.data.stocks import _infer_exchange
        self.assertEqual(_infer_exchange('RELIANCE.NS'), 'NSE')

    def test_infer_exchange_lse(self):
        from tradekit.data.stocks import _infer_exchange
        self.assertEqual(_infer_exchange('SHEL.L'),      'LSE')

    def test_infer_exchange_index(self):
        from tradekit.data.stocks import _infer_exchange
        self.assertEqual(_infer_exchange('^GSPC'),       'index')

    def test_infer_exchange_bse(self):
        from tradekit.data.stocks import _infer_exchange
        self.assertEqual(_infer_exchange('TCS.BO'),      'BSE')

    def test_infer_exchange_hkex(self):
        from tradekit.data.stocks import _infer_exchange
        self.assertEqual(_infer_exchange('0700.HK'),     'HKEX')

    def test_infer_exchange_asx(self):
        from tradekit.data.stocks import _infer_exchange
        self.assertEqual(_infer_exchange('CBA.AX'),      'ASX')


# ── DataProviderFactory ───────────────────────────────────────────────────────

class TestDataProviderFactory(unittest.TestCase):
    """
    Factory tests.  ccxt is not installed so we pre-inject a mock into
    sys.modules for the duration of each test.  No reload() — we rely on
    the lazy ccxt import inside CryptoDataProvider.__init__.
    """

    def _ccxt_patch(self):
        mock_ex = MagicMock()
        mock_ccxt = _make_mock_ccxt(mock_ex)
        return patch.dict('sys.modules', {'ccxt': mock_ccxt})

    def test_for_crypto_symbol(self):
        from tradekit.data.factory import DataProviderFactory
        from tradekit.data.crypto  import CryptoDataProvider
        with self._ccxt_patch():
            factory  = DataProviderFactory()
            provider = factory.for_symbol('BTC/USDT')
        self.assertIsInstance(provider, CryptoDataProvider)

    def test_for_equity_symbol(self):
        from tradekit.data.factory import DataProviderFactory
        from tradekit.data.stocks  import StockDataProvider
        factory  = DataProviderFactory()
        provider = factory.for_symbol('AAPL')
        self.assertIsInstance(provider, StockDataProvider)

    def test_crypto_provider_cached(self):
        from tradekit.data.factory import DataProviderFactory
        with self._ccxt_patch():
            factory = DataProviderFactory()
            p1 = factory.for_symbol('BTC/USDT')
            p2 = factory.for_symbol('ETH/USDT')
        self.assertIs(p1, p2)

    def test_stocks_provider_cached(self):
        from tradekit.data.factory import DataProviderFactory
        factory = DataProviderFactory()
        p1 = factory.for_symbol('AAPL')
        p2 = factory.for_symbol('TSLA')
        self.assertIs(p1, p2)

    def test_get_provider_equity(self):
        """Module-level get_provider() returns StockDataProvider for equities."""
        import tradekit.data.factory as f
        f._default_factory = None   # reset singleton
        from tradekit.data         import get_provider
        from tradekit.data.stocks  import StockDataProvider
        provider = get_provider('MSFT')
        self.assertIsInstance(provider, StockDataProvider)
        f._default_factory = None   # clean up

    def test_get_provider_crypto(self):
        """Module-level get_provider() returns CryptoDataProvider for crypto."""
        import tradekit.data.factory as f
        f._default_factory = None
        with self._ccxt_patch():
            from tradekit.data        import get_provider
            from tradekit.data.crypto import CryptoDataProvider
            provider = get_provider('ETH/USDT')
        self.assertIsInstance(provider, CryptoDataProvider)
        f._default_factory = None


if __name__ == '__main__':
    unittest.main()
