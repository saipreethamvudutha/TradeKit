"""
===============================================================================
  TradeKit Example 01 — Fetch Stock OHLCV Data
===============================================================================

What this script does
---------------------
  1. Creates a StockDataProvider (uses yfinance as the free data backend)
  2. Fetches 20 daily bars for Apple Inc. (AAPL)
  3. Prints a rich-formatted OHLCV table in the terminal
  4. Demonstrates accessing individual bar fields programmatically

Expected output (abbreviated)
------------------------------
  ╭──────────────────────────────────────────────────────────────────╮
  │  AAPL  1d bars  ·  US                                           │
  ├────────────────┬──────────┬──────────┬──────────┬──────────┬────┤
  │  Date (UTC)    │  Open    │  High    │  Low     │  Close   │ …  │
  ├────────────────┼──────────┼──────────┼──────────┼──────────┼────┤
  │  2024-01-02    │  184.34  │  185.88  │  183.43  │  185.54  │ …  │
  │  …             │  …       │  …       │  …       │  …       │ …  │
  ╰──────────────────────────────────────────────────────────────────╯

Prerequisites
-------------
  pip install yfinance rich

No API keys are required for this example.
===============================================================================
"""

# ─── Step 1: Import the data layer ───────────────────────────────────────────
#
# TradeKit's data module follows a simple layered design:
#   StockDataProvider  → fetches US equities via yfinance or Alpaca
#   CryptoDataProvider → fetches crypto pairs via CCXT (see example 02)
#   get_provider()     → auto-selects based on symbol format (see example 03)

from tradekit.data    import StockDataProvider
from tradekit.display import show_ohlcv_table

# ─── Step 2: Create the data provider ────────────────────────────────────────
#
# StockDataProvider with no arguments uses:
#   • Alpaca (if ALPACA_API_KEY + ALPACA_SECRET_KEY are in .env)
#   • yfinance (free, no API key required) — as fallback
#
# Since we haven't set Alpaca keys here, yfinance will be used automatically.

provider = StockDataProvider()

print("Fetching AAPL daily bars from Yahoo Finance...")
print()

# ─── Step 3: Fetch OHLCV bars ────────────────────────────────────────────────
#
# fetch_ohlcv() returns a MarketData object containing:
#   • symbol, asset_type, exchange, timeframe
#   • bars  — a list of OHLCV objects (oldest to newest)
#
# Parameters:
#   symbol    : str  — ticker in Yahoo Finance format ('AAPL', 'TSLA', '^GSPC')
#   timeframe : str  — '1m','5m','15m','1h','1d','1w','1M'
#   limit     : int  — number of most-recent bars to return

data = provider.fetch_ohlcv('AAPL', timeframe='1d', limit=20)

# ─── Step 4: Display the OHLCV table ─────────────────────────────────────────
#
# show_ohlcv_table() uses the rich library to render a coloured table:
#   • Green  = high prices
#   • Red    = low prices
#   • Cyan   = close prices
#   • Last column shows % change vs the previous bar

show_ohlcv_table(data)

# ─── Step 5: Access individual fields programmatically ───────────────────────
#
# MarketData exposes convenience properties for each price series.
# These return plain Python lists, ready for further analysis.

print(f"Symbol      : {data.symbol}")
print(f"Asset type  : {data.asset_type}")
print(f"Exchange    : {data.exchange}")
print(f"Bars fetched: {len(data)}")
print(f"Latest close: ${data.latest_close:.2f}")
print()

# Access the most recent bar directly
latest = data.latest_bar
print(f"Most recent bar:")
print(f"  Open   : ${latest.open:.2f}")
print(f"  High   : ${latest.high:.2f}")
print(f"  Low    : ${latest.low:.2f}")
print(f"  Close  : ${latest.close:.2f}")
print(f"  Volume : {latest.volume:,.0f}")

# You can also grab the full closing price series
closes = data.closes   # List[float], oldest → newest
print(f"\nAll closes  : {[round(c, 2) for c in closes[-5:]]!r}  (last 5)")
