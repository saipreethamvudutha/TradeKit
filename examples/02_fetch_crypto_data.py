"""
===============================================================================
  TradeKit Example 02 — Fetch Crypto OHLCV Data
===============================================================================

What this script does
---------------------
  1. Creates a CryptoDataProvider connected to Binance (via CCXT)
  2. Fetches 24 hourly bars for BTC/USDT
  3. Prints a rich-formatted OHLCV table in the terminal
  4. Demonstrates accessing individual bar fields programmatically

Expected output (abbreviated)
------------------------------
  ╭──────────────────────────────────────────────────────────────────╮
  │  BTC/USDT  1h bars  ·  binance                                  │
  ├────────────────┬────────────┬────────────┬────────────┬──────────┤
  │  Date (UTC)    │  Open      │  High      │  Low       │  Close   │
  ├────────────────┼────────────┼────────────┼────────────┼──────────┤
  │  2024-01-15    │  42,500.00 │  42,750.00 │  42,300.00 │  42,600  │
  │  …             │  …         │  …         │  …         │  …       │
  ╰──────────────────────────────────────────────────────────────────╯

Prerequisites
-------------
  pip install ccxt rich

No API keys are required for public market data (OHLCV, ticker).
===============================================================================
"""

# ─── Step 1: Import the crypto data provider ─────────────────────────────────
#
# CryptoDataProvider wraps the CCXT library, which supports 100+ exchanges.
# Default exchange is Binance (configurable via EXCHANGE_ID in .env).

from tradekit.data    import CryptoDataProvider
from tradekit.display import show_ohlcv_table, show_price_panel

# ─── Step 2: Create the provider ─────────────────────────────────────────────
#
# With no arguments, CryptoDataProvider reads from environment variables:
#   EXCHANGE_ID         — which exchange to use (default: 'binance')
#   EXCHANGE_API_KEY    — optional; only needed for private endpoints
#   EXCHANGE_API_SECRET — optional; only needed for private endpoints
#   EXCHANGE_SANDBOX    — 'true' to use testnet (default: 'true')
#
# Public data (OHLCV, tickers, order book) never requires API keys.

provider = CryptoDataProvider(
    exchange_id = 'binance',   # change to 'coinbasepro', 'kraken', 'okx', etc.
    sandbox     = False,       # use the real Binance API (read-only endpoints)
)

print("Fetching BTC/USDT hourly bars from Binance (CCXT)...")
print()

# ─── Step 3: Fetch OHLCV bars ────────────────────────────────────────────────
#
# Crypto symbols use the base/quote format: 'BTC/USDT', 'ETH/BTC', 'SOL/USDT'
# This is the ccxt convention — identical to what you see on the exchange.
#
# timeframe options: '1m','3m','5m','15m','30m','1h','2h','4h','1d','1w','1M'
# limit: number of most-recent bars (max varies by exchange, usually 1000)

data = provider.fetch_ohlcv('BTC/USDT', timeframe='1h', limit=24)

# ─── Step 4: Display the table ───────────────────────────────────────────────

show_ohlcv_table(data)

# ─── Step 5: Fetch and display the live ticker price ─────────────────────────
#
# get_latest_price() hits the exchange's ticker endpoint (not OHLCV) and
# returns the most recent trade price as a float.

print("Fetching live BTC/USDT price...")
live_price = provider.get_latest_price('BTC/USDT')

# Show a price panel — pass the previous close for the Δ% calculation
prev_close = data.bars[-2].close if len(data.bars) >= 2 else None
show_price_panel('BTC/USDT', live_price, prev_close, asset_type='crypto')

# ─── Step 6: Programmatic access ─────────────────────────────────────────────

print(f"Symbol      : {data.symbol}")
print(f"Exchange    : {data.exchange}")
print(f"Bars fetched: {len(data)}")
print(f"Latest close: ${data.latest_close:,.2f}")

# Compute a simple 24-hour range
high_24h = max(data.highs)
low_24h  = min(data.lows)
print(f"24h High    : ${high_24h:,.2f}")
print(f"24h Low     : ${low_24h:,.2f}")
print(f"24h Range   : ${high_24h - low_24h:,.2f}")
