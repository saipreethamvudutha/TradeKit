```
 _____              _        _  ___ _
|_   _| __ __ _  __| | ___  | |/ (_) |_
  | || '__/ _` |/ _` |/ _ \ | ' /| | __|
  | || | | (_| | (_| |  __/ | . \| | |_
  |_||_|  \__,_|\__,_|\___| |_|\_\_|\__|
```

**Unified Market Data & Order Execution — Stocks + Crypto**

![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue)
![License MIT](https://img.shields.io/badge/license-MIT-green)
![Tests](https://img.shields.io/badge/tests-64%20passing-brightgreen)

---

TradeKit gives you a **single, consistent Python API** for fetching OHLCV market data and placing paper/live orders across **US equities** (Alpaca + yfinance) and **100+ crypto exchanges** (CCXT).  No per-asset-class boilerplate — one interface, two asset classes, any symbol.

---

## Features

| Feature | Stocks | Crypto |
|---|---|---|
| OHLCV bar data | yfinance (free) / Alpaca | CCXT (Binance, Kraken, …) |
| Live price | Alpaca / yfinance | CCXT ticker |
| Paper orders | Alpaca paper API | Exchange sandbox |
| Live orders | Alpaca live API | Any CCXT exchange |
| Auto-detect asset from symbol | ✓ | ✓ |
| Rich terminal UI | ✓ | ✓ |
| Zero-config (no API keys) | ✓ via yfinance | ✓ public endpoints |

---

## Installation

```bash
git clone https://github.com/saipreethamvudutha/TradeKit
cd TradeKit
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your API keys:

```bash
cp .env.example .env
```

---

## Quick Start

```python
from tradekit.data    import get_provider
from tradekit.display import show_ohlcv_table

# Auto-detect: 'AAPL' → StockDataProvider, 'BTC/USDT' → CryptoDataProvider
provider = get_provider('AAPL')
data     = provider.fetch_ohlcv('AAPL', timeframe='1d', limit=20)
show_ohlcv_table(data)

print(data.latest_close)   # → float
print(data.closes[-5:])    # → [181.2, 183.5, 185.1, 184.7, 186.0]
```

No API keys required for this example — yfinance is used automatically.

---

## CLI Reference

```
python main.py <command> [options]
```

| Command | Example | Description |
|---|---|---|
| `price` | `python main.py price AAPL` | Latest price with Δ% panel |
| `price` | `python main.py price BTC/USDT` | Crypto price panel |
| `bars` | `python main.py bars AAPL -t 1d -n 20` | OHLCV table |
| `bars` | `python main.py bars BTC/USDT -t 1h -n 24` | Hourly crypto bars |
| `compare` | `python main.py compare AAPL TSLA BTC/USDT` | Side-by-side table |
| `demo` | `python main.py demo` | Full showcase, no API keys |

### Timeframe options

`1m` `5m` `15m` `30m` `1h` `4h` `1d` `1w` `1M`

---

## Environment Variables

Copy `.env.example` → `.env` and fill in your credentials.

### Alpaca (US Stocks)

| Variable | Description | Default |
|---|---|---|
| `ALPACA_API_KEY` | Alpaca key ID | — |
| `ALPACA_SECRET_KEY` | Alpaca secret key | — |
| `ALPACA_PAPER_TRADING` | `true` = paper, `false` = live | `true` |

Get a free Alpaca account at [alpaca.markets](https://alpaca.markets).
Data (OHLCV, prices) uses the free Alpaca Data API.
If no Alpaca keys are set, **yfinance** is used as a free fallback.

### Crypto Exchange (CCXT)

| Variable | Description | Default |
|---|---|---|
| `EXCHANGE_ID` | CCXT exchange ID | `binance` |
| `EXCHANGE_API_KEY` | Exchange API key | — |
| `EXCHANGE_API_SECRET` | Exchange API secret | — |
| `EXCHANGE_SANDBOX` | `true` = testnet, `false` = live | `true` |

**Public endpoints** (OHLCV, tickers) require **no API key**.
API keys are only needed for placing orders.

---

## Supported Exchanges & Markets

### Stocks (via yfinance)
- US equities: `AAPL`, `TSLA`, `NVDA`, `MSFT`
- Indian NSE: `RELIANCE.NS`, `TCS.NS`
- London LSE: `SHEL.L`
- Indices: `^GSPC` (S&P 500), `^DJI` (Dow Jones)

### Crypto (via CCXT — 100+ exchanges)
Binance · Coinbase · Kraken · OKX · Bybit · Kucoin · Bitfinex · Huobi · Gate.io · and 90+ more

Set `EXCHANGE_ID` to switch exchanges. See [CCXT supported exchanges](https://github.com/ccxt/ccxt#supported-cryptocurrency-exchange-markets).

---

## Architecture

```
tradekit/
├── data/                     # Market data layer
│   ├── base.py               # OHLCV, MarketData, DataProvider (abstract)
│   ├── crypto.py             # CryptoDataProvider  (CCXT)
│   ├── stocks.py             # StockDataProvider   (Alpaca + yfinance)
│   └── factory.py            # get_provider(symbol) → auto-detect
│
├── orders/                   # Order execution layer
│   ├── base.py               # Order, OrderResult, OrderExecutor (abstract)
│   ├── crypto.py             # CryptoOrderExecutor (CCXT)
│   ├── stocks.py             # StockOrderExecutor  (Alpaca)
│   └── factory.py            # get_executor(symbol) → auto-detect
│
└── display/                  # Terminal UI layer
    └── rich_ui.py            # rich-based panels, tables, banners
```

**Auto-detection rule** (used by `get_provider` and `get_executor`):

```
symbol contains '/'  →  crypto    (BTC/USDT, ETH/BTC, SOL/USDT)
symbol has no '/'   →  equity    (AAPL, TSLA, RELIANCE.NS)
```

---

## Data Layer API

```python
from tradekit.data import get_provider, StockDataProvider, CryptoDataProvider

# Auto-detect
provider = get_provider('BTC/USDT')          # → CryptoDataProvider
provider = get_provider('AAPL')              # → StockDataProvider

# Manual
stock  = StockDataProvider()                 # uses yfinance by default
crypto = CryptoDataProvider(exchange_id='kraken', sandbox=False)

# Fetch OHLCV bars
data = provider.fetch_ohlcv('AAPL', timeframe='1d', limit=200)

# MarketData properties
data.symbol          # 'AAPL'
data.asset_type      # 'equity' or 'crypto'
data.exchange        # 'US', 'binance', 'alpaca', etc.
data.latest_close    # float: most recent close price
data.latest_bar      # OHLCV: most recent bar
data.closes          # List[float]: all close prices
data.highs           # List[float]: all highs
data.volumes         # List[float]: all volumes
len(data)            # int: number of bars

# Live price
price = provider.get_latest_price('AAPL')    # float
```

---

## Order Layer API

```python
from tradekit.orders import (
    Order, OrderSide, OrderType, OrderStatus,
    StockOrderExecutor, CryptoOrderExecutor,
)

# Stock paper order (Alpaca)
executor = StockOrderExecutor(paper_trading=True)

order = Order(
    symbol     = 'AAPL',
    side       = OrderSide.BUY,
    qty        = 10,
    order_type = OrderType.MARKET,
)

result = executor.place_order(order)

# OrderResult fields
result.order_id       # exchange-assigned ID
result.status         # OrderStatus.FILLED / PENDING / PARTIAL / …
result.filled_qty     # float
result.filled_price   # float (average fill price)
result.commission     # float

# Crypto sandbox order (CCXT)
executor = CryptoOrderExecutor(exchange_id='binance', sandbox=True)
result   = executor.place_order(
    Order('BTC/USDT', OrderSide.BUY, qty=0.001,
          order_type=OrderType.LIMIT, price=50_000.0)
)
```

---

## Running Tests

```bash
pytest tests/ -v
```

Expected output:

```
tests/unit/test_data.py::TestOHLCV::test_fields             PASSED
tests/unit/test_data.py::TestOHLCV::test_to_list            PASSED
...
tests/unit/test_orders.py::TestStockOrderExecutor::...      PASSED

====== 64 passed in 0.42s ======
```

All 64 tests run offline — **no network calls, no API keys required**.

---

## Examples

| File | What it demonstrates |
|---|---|
| `examples/01_fetch_stock_data.py` | Fetch + display AAPL OHLCV bars |
| `examples/02_fetch_crypto_data.py` | Fetch + display BTC/USDT bars |
| `examples/03_compare_assets.py` | Side-by-side multi-asset comparison |
| `examples/04_place_paper_order.py` | Paper order placement + result display |

```bash
python examples/01_fetch_stock_data.py
python examples/02_fetch_crypto_data.py
python examples/03_compare_assets.py
python examples/04_place_paper_order.py
```

---

## Notebook

Open the interactive walkthrough in Jupyter:

```bash
jupyter notebook notebooks/getting_started.ipynb
```

The notebook covers all 8 topics: imports → detect asset type → fetch stocks → fetch crypto → pandas analysis → paper stock order → paper crypto order.

---

## Contributing

1. Fork the repo
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Make your changes and add tests
4. Run the test suite: `pytest tests/ -v`
5. Submit a pull request

---

## License

[MIT License](LICENSE) — free to use, modify, and distribute.

---

*Built with Python · CCXT · yfinance · Alpaca · rich*
