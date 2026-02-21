"""
===============================================================================
  TradeKit Example 03 — Compare Stocks and Crypto Side by Side
===============================================================================

What this script does
---------------------
  1. Uses get_provider() to auto-detect provider type from the symbol format
  2. Fetches 30 daily bars for AAPL, TSLA, BTC/USDT, and ETH/USDT
  3. Displays all four in a single rich comparison table

Expected output
---------------
  ╔═══════════════════════════════════════════════════════════════╗
  ║  Asset Comparison                                             ║
  ╠═══════════╦════════╦══════════╦═════════╦══════╦═════════════╣
  ║  Symbol   ║  Type  ║ Exchange ║ Bars    ║Close ║  Δ% (last)  ║
  ╠═══════════╬════════╬══════════╬═════════╬══════╬═════════════╣
  ║  AAPL     ║ equity ║ US       ║  30     ║ …    ║  +0.45%     ║
  ║  TSLA     ║ equity ║ US       ║  30     ║ …    ║  -1.20%     ║
  ║  BTC/USDT ║ crypto ║ binance  ║  30     ║ …    ║  +2.10%     ║
  ║  ETH/USDT ║ crypto ║ binance  ║  30     ║ …    ║  +1.87%     ║
  ╚═══════════╩════════╩══════════╩═════════╩══════╩═════════════╝

Prerequisites
-------------
  pip install yfinance ccxt rich

API keys are not required for this example.
===============================================================================
"""

# ─── Step 1: Import the auto-detecting provider factory ──────────────────────
#
# get_provider() inspects the symbol string:
#   • 'AAPL'     → no '/' → StockDataProvider  (uses yfinance)
#   • 'BTC/USDT' → has '/' → CryptoDataProvider (uses CCXT / Binance)
#
# This means your code doesn't need to branch on asset type — just pass
# any symbol and the right backend is selected automatically.

from tradekit.data    import get_provider
from tradekit.display import show_comparison
from rich.console     import Console

console = Console()

# ─── Step 2: Define the symbols to compare ───────────────────────────────────
#
# Mix stocks and crypto freely — TradeKit handles both with the same API.

SYMBOLS = ['AAPL', 'TSLA', 'BTC/USDT', 'ETH/USDT']
TIMEFRAME = '1d'
LIMIT     = 30      # fetch 30 daily bars for each symbol

# ─── Step 3: Fetch data for each symbol ──────────────────────────────────────
#
# We loop over all symbols and collect MarketData objects.
# If any symbol fails (network error, bad ticker), we skip it gracefully
# rather than crashing the entire comparison.

results = []

for symbol in SYMBOLS:
    console.print(f"  Fetching [cyan]{symbol}[/] ({TIMEFRAME} × {LIMIT})…",
                  end=" ")

    try:
        # get_provider() returns the right DataProvider for this symbol
        provider = get_provider(symbol)

        # fetch_ohlcv() returns a MarketData object
        data = provider.fetch_ohlcv(symbol, timeframe=TIMEFRAME, limit=LIMIT)

        results.append(data)
        console.print(f"[green]OK[/] ({len(data)} bars)")

    except Exception as exc:
        console.print(f"[red]FAILED[/] — {exc}")

console.print()

# ─── Step 4: Display the comparison table ────────────────────────────────────
#
# show_comparison() accepts a list of MarketData objects and renders a
# rich table with columns for:
#   Symbol, Asset Type, Exchange, Timeframe, # Bars,
#   Latest Close, 30-bar High, 30-bar Low, Δ% (last bar)

if results:
    show_comparison(results)
else:
    console.print("[red]No data was retrieved. Check your internet connection.[/]")

# ─── Step 5: Programmatic analysis ───────────────────────────────────────────
#
# You can also iterate over results and compute your own metrics.

console.print("[bold bright_yellow]Summary[/]")
for md in results:
    if not md.bars:
        continue

    latest  = md.latest_close
    high    = max(md.highs)
    low     = min(md.lows)
    rng_pct = (high - low) / low * 100 if low else 0

    print(f"  {md.symbol:<12}  close={latest:>12,.2f}  "
          f"range={rng_pct:.1f}%  bars={len(md)}")
