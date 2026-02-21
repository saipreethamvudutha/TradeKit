"""
===============================================================================
  TradeKit Example 04 — Place Paper Orders (Stocks + Crypto)
===============================================================================

What this script does
---------------------
  1. Places a paper market buy order for AAPL via Alpaca (paper trading)
  2. Places a paper limit buy order for BTC/USDT via CCXT (sandbox)
  3. Displays rich-formatted order confirmation panels for both

IMPORTANT: This script uses paper/sandbox trading — no real money is used.
  • Stock orders go to Alpaca paper-api (paper-api.alpaca.markets)
  • Crypto orders go to the exchange sandbox (most exchanges have one)

Prerequisites
-------------
  pip install requests ccxt rich

Required environment variables (set in .env)
---------------------------------------------
  ALPACA_API_KEY    — your Alpaca key ID
  ALPACA_SECRET_KEY — your Alpaca secret key
  EXCHANGE_API_KEY    — exchange API key (for crypto)
  EXCHANGE_API_SECRET — exchange API secret (for crypto)

Get a free Alpaca account at: https://alpaca.markets
===============================================================================
"""

# ─── Step 1: Load environment variables ──────────────────────────────────────
#
# We use python-dotenv to load .env if it exists.
# You can also export the variables directly in your shell.

try:
    from dotenv import load_dotenv
    load_dotenv()
    print("Loaded .env file")
except ImportError:
    print("python-dotenv not installed — reading from environment variables")

import os

# ─── Step 2: Import order types ──────────────────────────────────────────────
#
# Order         — the trade instruction dataclass
# OrderSide     — BUY or SELL
# OrderType     — MARKET (default) or LIMIT
# OrderStatus   — FILLED, PENDING, PARTIAL, CANCELLED, REJECTED
# show_order_result() — renders a rich panel for the result

from tradekit.orders  import Order, OrderSide, OrderType
from tradekit.orders  import StockOrderExecutor, CryptoOrderExecutor
from tradekit.display import show_order_result
from rich.console     import Console

console = Console()

# ─── Step 3: Paper stock order via Alpaca ────────────────────────────────────
#
# StockOrderExecutor sends orders to Alpaca's paper trading API by default.
# No real money is involved — it's a simulated brokerage environment.
#
# paper_trading=True   → https://paper-api.alpaca.markets/v2/orders
# paper_trading=False  → https://api.alpaca.markets/v2/orders  (real money!)

console.rule("[bold bright_yellow]Stock Order — AAPL via Alpaca (Paper)[/]")

alpaca_key    = os.getenv('ALPACA_API_KEY')
alpaca_secret = os.getenv('ALPACA_SECRET_KEY')

if not alpaca_key or not alpaca_secret:
    console.print(
        "[yellow]Alpaca credentials not set.[/] "
        "Set ALPACA_API_KEY and ALPACA_SECRET_KEY in .env to run this.\n"
        "Showing a mock result instead.\n"
    )
    # ── mock result for demonstration ──────────────────────────────────────
    from tradekit.orders.base import OrderResult, OrderStatus
    mock_stock_result = OrderResult(
        order_id      = 'mock-alp-001',
        client_id     = 'tradekit-example-04',
        symbol        = 'AAPL',
        side          = 'buy',
        status        = OrderStatus.FILLED,
        requested_qty = 5.0,
        filled_qty    = 5.0,
        filled_price  = 191.50,
        commission    = 0.0,
        timestamp     = '2024-01-15T14:30:00Z',
        raw           = {},
    )
    show_order_result(mock_stock_result)
else:
    # Build the executor — defaults to paper trading
    stock_executor = StockOrderExecutor(
        api_key       = alpaca_key,
        secret_key    = alpaca_secret,
        paper_trading = True,   # always True for this example!
    )

    # Build a market buy order for 5 shares of AAPL
    # OrderType.MARKET (default) fills immediately at the best available price.
    stock_order = Order(
        symbol     = 'AAPL',
        side       = OrderSide.BUY,
        qty        = 5,
        order_type = OrderType.MARKET,
        client_id  = 'tradekit-example-04',  # optional reference ID
    )

    console.print(f"Submitting paper order: {stock_order.side.value.upper()} "
                  f"{stock_order.qty} {stock_order.symbol} @ MARKET")

    try:
        # place_order() submits to Alpaca and returns an OrderResult
        stock_result = stock_executor.place_order(stock_order)
        show_order_result(stock_result)
    except Exception as exc:
        console.print(f"[red]Order failed:[/] {exc}\n")


# ─── Step 4: Paper crypto order via CCXT sandbox ─────────────────────────────
#
# CryptoOrderExecutor uses the CCXT library to place orders.
# sandbox=True routes to the exchange's testnet environment.
#
# NOTE: Not all exchanges support sandbox mode. Binance does for futures,
# but spot sandbox may not be available. If it fails, the error is shown.

console.rule("[bold bright_yellow]Crypto Order — BTC/USDT via Binance (Sandbox)[/]")

exchange_key    = os.getenv('EXCHANGE_API_KEY')
exchange_secret = os.getenv('EXCHANGE_API_SECRET')

if not exchange_key or not exchange_secret:
    console.print(
        "[yellow]Exchange credentials not set.[/] "
        "Set EXCHANGE_API_KEY and EXCHANGE_API_SECRET in .env to run this.\n"
        "Showing a mock result instead.\n"
    )
    # ── mock result for demonstration ──────────────────────────────────────
    from tradekit.orders.base import OrderResult, OrderStatus
    mock_crypto_result = OrderResult(
        order_id      = 'mock-ccxt-XYZ789',
        client_id     = None,
        symbol        = 'BTC/USDT',
        side          = 'buy',
        status        = OrderStatus.FILLED,
        requested_qty = 0.001,
        filled_qty    = 0.001,
        filled_price  = 67_450.0,
        commission    = 0.067,
        timestamp     = '2024-01-15T14:31:00Z',
        raw           = {},
    )
    show_order_result(mock_crypto_result)
else:
    # Build the executor with sandbox mode enabled
    crypto_executor = CryptoOrderExecutor(
        exchange_id = 'binance',
        api_key     = exchange_key,
        api_secret  = exchange_secret,
        sandbox     = True,     # use testnet — no real money!
    )

    # Build a limit buy order for 0.001 BTC at a low limit price
    # OrderType.LIMIT requires a price — order rests in the book until filled.
    crypto_order = Order(
        symbol     = 'BTC/USDT',
        side       = OrderSide.BUY,
        qty        = 0.001,            # 0.001 BTC
        order_type = OrderType.LIMIT,
        price      = 50_000.0,         # limit price in USDT
    )

    console.print(f"Submitting paper order: {crypto_order.side.value.upper()} "
                  f"{crypto_order.qty} {crypto_order.symbol} "
                  f"@ LIMIT ${crypto_order.price:,.2f}")

    try:
        crypto_result = crypto_executor.place_order(crypto_order)
        show_order_result(crypto_result)
    except Exception as exc:
        console.print(f"[red]Order failed:[/] {exc}\n")

console.print("[bold bright_green]Example 04 complete![/]")
