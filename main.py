"""
TradeKit CLI — fetch prices, OHLCV bars, compare assets, and run a demo.

Usage
-----
    python main.py price AAPL
    python main.py price BTC/USDT
    python main.py bars  AAPL           --timeframe 1d --limit 20
    python main.py bars  BTC/USDT       --timeframe 1h --limit 24
    python main.py compare AAPL TSLA BTC/USDT ETH/USDT
    python main.py demo
"""

import argparse
import sys
import os

# Load .env file if python-dotenv is installed (optional)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def cmd_price(args):
    """Fetch and display the latest price for one symbol."""
    from tradekit.data    import get_provider
    from tradekit.display import show_price_panel
    from tradekit.data.base import detect_asset_type

    symbol     = args.symbol
    asset_type = detect_asset_type(symbol)

    try:
        provider = get_provider(symbol)
        # Fetch two bars so we can show the change from previous close
        data = provider.fetch_ohlcv(symbol, timeframe='1d', limit=2)
        price      = data.latest_close
        prev_close = data.bars[-2].close if len(data.bars) >= 2 else None
        show_price_panel(symbol, price, prev_close, asset_type)
    except Exception as exc:
        from rich.console import Console
        Console().print(f"[bold red]Error:[/] {exc}")
        sys.exit(1)


def cmd_bars(args):
    """Fetch and display an OHLCV table for one symbol."""
    from tradekit.data    import get_provider
    from tradekit.display import show_ohlcv_table

    symbol    = args.symbol
    timeframe = args.timeframe
    limit     = args.limit

    try:
        provider = get_provider(symbol)
        data     = provider.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        show_ohlcv_table(data)
    except Exception as exc:
        from rich.console import Console
        Console().print(f"[bold red]Error:[/] {exc}")
        sys.exit(1)


def cmd_compare(args):
    """Fetch and compare multiple assets side by side."""
    from tradekit.data    import get_provider
    from tradekit.display import show_comparison
    from rich.console     import Console

    console = Console()
    results = []

    for symbol in args.symbols:
        try:
            provider = get_provider(symbol)
            data     = provider.fetch_ohlcv(symbol, timeframe=args.timeframe, limit=args.limit)
            results.append(data)
            console.print(f"  [{symbol}] fetched {len(data)} bars", style="bright_black")
        except Exception as exc:
            console.print(f"  [{symbol}] [red]error: {exc}[/]")

    if results:
        show_comparison(results)
    else:
        console.print("[red]No data retrieved.[/]")
        sys.exit(1)


def cmd_demo(args):
    """
    Run a full showcase using mock data — no API keys required.

    Demonstrates: welcome banner, price panel, OHLCV table,
    comparison table, and order result display.
    """
    from tradekit.display import (
        show_welcome, show_price_panel, show_ohlcv_table,
        show_order_result, show_comparison,
    )
    from tradekit.data.base   import MarketData, OHLCV
    from tradekit.orders.base import OrderResult, OrderStatus
    from rich.console         import Console

    console = Console()

    # ── welcome ───────────────────────────────────────────────────────────────
    show_welcome()

    # ── price panel (mocked) ─────────────────────────────────────────────────
    console.print("[bold bright_yellow]1. Price Panel[/]")
    show_price_panel('AAPL',     191.50, prev_close=188.20, asset_type='equity')
    show_price_panel('BTC/USDT', 67_450.0, prev_close=65_000.0, asset_type='crypto')

    # ── OHLCV table (mocked stock data) ──────────────────────────────────────
    console.print("[bold bright_yellow]2. OHLCV Table — AAPL (daily)[/]")
    stock_bars = [
        OHLCV(1_700_000_000_000 + i * 86_400_000,
              open  = 180.0 + i * 0.5,
              high  = 185.0 + i * 0.5,
              low   = 178.0 + i * 0.5,
              close = 182.0 + i * 0.8,
              volume= 55_000_000 + i * 500_000)
        for i in range(10)
    ]
    stock_data = MarketData(
        symbol='AAPL', asset_type='equity',
        exchange='NASDAQ', timeframe='1d', bars=stock_bars,
    )
    show_ohlcv_table(stock_data)

    # ── OHLCV table (mocked crypto data) ─────────────────────────────────────
    console.print("[bold bright_yellow]3. OHLCV Table — BTC/USDT (daily)[/]")
    crypto_bars = [
        OHLCV(1_700_000_000_000 + i * 86_400_000,
              open  = 60_000 + i * 500,
              high  = 62_000 + i * 500,
              low   = 59_000 + i * 400,
              close = 61_000 + i * 600,
              volume= 25_000 + i * 200)
        for i in range(8)
    ]
    crypto_data = MarketData(
        symbol='BTC/USDT', asset_type='crypto',
        exchange='binance', timeframe='1d', bars=crypto_bars,
    )
    show_ohlcv_table(crypto_data)

    # ── comparison table ──────────────────────────────────────────────────────
    console.print("[bold bright_yellow]4. Multi-Asset Comparison[/]")
    eth_bars = [
        OHLCV(1_700_000_000_000 + i * 86_400_000,
              open=3_200 + i*10, high=3_300 + i*10,
              low=3_150 + i*8,   close=3_250 + i*12, volume=15_000)
        for i in range(5)
    ]
    eth_data = MarketData(
        symbol='ETH/USDT', asset_type='crypto',
        exchange='binance', timeframe='1d', bars=eth_bars,
    )
    show_comparison([stock_data, crypto_data, eth_data])

    # ── order result ──────────────────────────────────────────────────────────
    console.print("[bold bright_yellow]5. Order Result[/]")
    mock_result = OrderResult(
        order_id      = 'demo-ord-abc123',
        client_id     = 'tradekit-demo',
        symbol        = 'AAPL',
        side          = 'buy',
        status        = OrderStatus.FILLED,
        requested_qty = 10.0,
        filled_qty    = 10.0,
        filled_price  = 191.50,
        commission    = 0.0,
        timestamp     = '2024-01-15T14:30:00Z',
        raw           = {},
    )
    show_order_result(mock_result)

    console.print("[bold bright_green]Demo complete![/]  "
                  "Set your API keys in [cyan].env[/] to fetch live data.")


# ── argument parser ───────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog        = 'tradekit',
        description = 'TradeKit — unified stocks & crypto data and orders CLI',
        formatter_class = argparse.RawDescriptionHelpFormatter,
        epilog = """
examples:
  python main.py demo
  python main.py price AAPL
  python main.py price BTC/USDT
  python main.py bars  AAPL --timeframe 1d --limit 20
  python main.py bars  BTC/USDT --timeframe 1h --limit 24
  python main.py compare AAPL TSLA BTC/USDT ETH/USDT
        """,
    )
    sub = parser.add_subparsers(dest='command', metavar='command')
    sub.required = True

    # ── price ─────────────────────────────────────────────────────────────────
    p_price = sub.add_parser('price', help='Show latest price for a symbol')
    p_price.add_argument('symbol', help="Ticker, e.g. AAPL or BTC/USDT")
    p_price.set_defaults(func=cmd_price)

    # ── bars ──────────────────────────────────────────────────────────────────
    p_bars = sub.add_parser('bars', help='Show OHLCV bars for a symbol')
    p_bars.add_argument('symbol',    help="Ticker, e.g. AAPL or BTC/USDT")
    p_bars.add_argument('--timeframe', '-t', default='1d',
                        help="Bar size (default: 1d)")
    p_bars.add_argument('--limit',    '-n', type=int, default=20,
                        help="Number of bars (default: 20)")
    p_bars.set_defaults(func=cmd_bars)

    # ── compare ───────────────────────────────────────────────────────────────
    p_cmp = sub.add_parser('compare', help='Compare multiple assets')
    p_cmp.add_argument('symbols', nargs='+', help="2+ tickers to compare")
    p_cmp.add_argument('--timeframe', '-t', default='1d',
                       help="Bar size (default: 1d)")
    p_cmp.add_argument('--limit', '-n', type=int, default=30,
                       help="Bars per asset (default: 30)")
    p_cmp.set_defaults(func=cmd_compare)

    # ── demo ──────────────────────────────────────────────────────────────────
    p_demo = sub.add_parser('demo', help='Run the full TradeKit showcase (no API keys needed)')
    p_demo.set_defaults(func=cmd_demo)

    return parser


def main():
    from tradekit.display import show_welcome
    show_welcome()

    parser = build_parser()
    args   = parser.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
