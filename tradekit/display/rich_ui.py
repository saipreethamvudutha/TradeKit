"""
TradeKit Rich UI — beautiful terminal output using the `rich` library.

Functions
---------
show_welcome()                                  — ASCII art banner
show_price_panel(symbol, price, prev, atype)    — colored price card
show_ohlcv_table(market_data)                   — OHLCV table with % change
show_order_result(result)                       — order confirmation panel
show_comparison(results)                        — multi-asset comparison table
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing   import List, Optional

try:
    from rich              import print as rprint
    from rich.console      import Console
    from rich.table        import Table
    from rich.panel        import Panel
    from rich.text         import Text
    from rich.columns      import Columns
    from rich.align        import Align
    from rich              import box
except ImportError as e:
    raise ImportError(
        "rich is required for TradeKit display. "
        "Install it with: pip install rich"
    ) from e

# Module-level console — used by all display functions
console = Console()

# ── colour palette ────────────────────────────────────────────────────────────
_GREEN  = "bright_green"
_RED    = "bright_red"
_YELLOW = "bright_yellow"
_CYAN   = "bright_cyan"
_BLUE   = "bright_blue"
_WHITE  = "white"
_GREY   = "bright_black"


# ── helpers ───────────────────────────────────────────────────────────────────

def _pct_color(pct: float) -> str:
    """Return a rich colour string based on sign of *pct*."""
    if pct > 0:
        return _GREEN
    if pct < 0:
        return _RED
    return _GREY


def _fmt_price(price: float, decimals: int = 2) -> str:
    """Format a price with comma thousands separator."""
    return f"{price:,.{decimals}f}"


def _ts_to_date(ts_ms: int) -> str:
    """Convert Unix millisecond timestamp → 'YYYY-MM-DD HH:MM' string (UTC)."""
    dt = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc)
    return dt.strftime('%Y-%m-%d %H:%M')


# ── public display functions ──────────────────────────────────────────────────

def show_welcome() -> None:
    """
    Print a large ASCII art banner and tagline for TradeKit.

    Call this once at application startup to greet the user.
    """
    banner = r"""
 _____              _        _  ___ _
|_   _| __ __ _  __| | ___  | |/ (_) |_
  | || '__/ _` |/ _` |/ _ \ | ' /| | __|
  | || | | (_| | (_| |  __/ | . \| | |_
  |_||_|  \__,_|\__,_|\___| |_|\_\_|\__|
"""
    tagline = "  Unified Market Data & Order Execution — Stocks + Crypto"

    title = Text(banner, style=f"bold {_CYAN}", justify="center")
    sub   = Text(tagline, style=f"bold {_YELLOW}", justify="center")

    panel = Panel(
        Align.center(title + "\n" + sub),
        border_style=_BLUE,
        padding=(0, 2),
    )
    console.print(panel)
    console.print()


def show_price_panel(
    symbol:     str,
    price:      float,
    prev_close: Optional[float] = None,
    asset_type: str = 'equity',
) -> None:
    """
    Display a colored price card for a single symbol.

    Shows the current price and, if *prev_close* is supplied, the
    absolute change and percentage change from the previous close.

    Parameters
    ----------
    symbol     : str           Ticker symbol (e.g. 'AAPL', 'BTC/USDT')
    price      : float         Current price
    prev_close : float | None  Previous closing price (for change calculation)
    asset_type : str           'crypto' or 'equity' (affects icon)
    """
    icon = "₿" if asset_type == 'crypto' else "📈"

    text = Text()
    text.append(f"  {icon}  {symbol}\n", style=f"bold {_WHITE}")
    text.append(f"  ${_fmt_price(price)}\n", style=f"bold {_CYAN}")

    if prev_close is not None and prev_close != 0:
        change     = price - prev_close
        change_pct = (change / prev_close) * 100
        color      = _pct_color(change_pct)
        sign       = "+" if change >= 0 else ""
        text.append(
            f"  {sign}{_fmt_price(change)}  ({sign}{change_pct:.2f}%)\n",
            style=f"bold {color}",
        )

    panel = Panel(
        text,
        title=f"[bold {_YELLOW}]Live Price[/]",
        border_style=_BLUE,
        width=40,
    )
    console.print(panel)


def show_ohlcv_table(market_data) -> None:
    """
    Display a rich table of OHLCV bars with a % change column.

    Parameters
    ----------
    market_data : MarketData   Populated MarketData object with bars.
    """
    md = market_data  # short alias

    table = Table(
        title       = f"[bold {_CYAN}]{md.symbol}[/]  "
                      f"[{_GREY}]{md.timeframe} bars  ·  {md.exchange}[/]",
        box         = box.ROUNDED,
        border_style= _BLUE,
        header_style= f"bold {_YELLOW}",
        show_lines  = False,
    )

    # Define columns
    table.add_column("Date (UTC)",  style=_GREY,  no_wrap=True)
    table.add_column("Open",        style=_WHITE,  justify="right")
    table.add_column("High",        style=_GREEN,  justify="right")
    table.add_column("Low",         style=_RED,    justify="right")
    table.add_column("Close",       style=_CYAN,   justify="right")
    table.add_column("Volume",      style=_WHITE,  justify="right")
    table.add_column("% Change",    justify="right")

    bars = md.bars
    for i, bar in enumerate(bars):
        # Calculate % change vs previous bar
        if i > 0:
            prev_close = bars[i - 1].close
            if prev_close != 0:
                pct = (bar.close - prev_close) / prev_close * 100
                pct_str = f"{'+' if pct >= 0 else ''}{pct:.2f}%"
                pct_color = _pct_color(pct)
            else:
                pct_str   = "—"
                pct_color = _GREY
        else:
            pct_str   = "—"
            pct_color = _GREY

        # Determine number of decimal places based on price magnitude
        decimals = 2 if bar.close > 1 else 6

        table.add_row(
            _ts_to_date(bar.timestamp),
            _fmt_price(bar.open,  decimals),
            _fmt_price(bar.high,  decimals),
            _fmt_price(bar.low,   decimals),
            _fmt_price(bar.close, decimals),
            f"{bar.volume:,.0f}",
            f"[{pct_color}]{pct_str}[/]",
        )

    console.print(table)
    console.print(
        f"  [{_GREY}]{len(bars)} bars · latest close: "
        f"[{_CYAN}]{_fmt_price(md.latest_close or 0, 2)}[/][/]"
    )
    console.print()


def show_order_result(result) -> None:
    """
    Display a formatted order confirmation panel.

    Parameters
    ----------
    result : OrderResult   Result returned by an OrderExecutor.
    """
    status_color = {
        'filled':    _GREEN,
        'pending':   _YELLOW,
        'partial':   _YELLOW,
        'cancelled': _RED,
        'rejected':  _RED,
    }.get(result.status.value if hasattr(result.status, 'value')
          else str(result.status), _WHITE)

    status_str = (result.status.value if hasattr(result.status, 'value')
                  else str(result.status)).upper()

    text = Text()
    text.append(f"  Order ID : {result.order_id}\n",   style=_WHITE)
    text.append(f"  Symbol   : {result.symbol}\n",     style=f"bold {_CYAN}")
    text.append(f"  Side     : {result.side.upper()}\n",
                style=f"bold {'green' if result.side == 'buy' else 'red'}")
    text.append(f"  Qty      : {result.requested_qty}\n", style=_WHITE)
    text.append(f"  Status   : {status_str}\n",        style=f"bold {status_color}")

    if result.filled_qty > 0:
        text.append(f"  Filled   : {result.filled_qty} @ "
                    f"${_fmt_price(result.filled_price)}\n", style=_GREEN)

    if result.commission > 0:
        text.append(f"  Fee      : ${result.commission:.4f}\n", style=_GREY)

    text.append(f"  Time     : {result.timestamp}\n",  style=_GREY)

    panel = Panel(
        text,
        title=f"[bold {_YELLOW}]Order Confirmation[/]",
        border_style=status_color,
        padding=(0, 1),
    )
    console.print(panel)
    console.print()


def show_comparison(results: List) -> None:
    """
    Display a side-by-side comparison table for multiple assets.

    Parameters
    ----------
    results : list[MarketData]  List of MarketData objects to compare.
    """
    table = Table(
        title       = f"[bold {_CYAN}]Asset Comparison[/]",
        box         = box.DOUBLE_EDGE,
        border_style= _BLUE,
        header_style= f"bold {_YELLOW}",
        show_lines  = True,
    )

    table.add_column("Symbol",     style=f"bold {_WHITE}", no_wrap=True)
    table.add_column("Type",       style=_GREY)
    table.add_column("Exchange",   style=_GREY)
    table.add_column("Timeframe",  style=_GREY)
    table.add_column("# Bars",     justify="right", style=_WHITE)
    table.add_column("Latest Close", justify="right", style=_CYAN)
    table.add_column("High",       justify="right", style=_GREEN)
    table.add_column("Low",        justify="right", style=_RED)
    table.add_column("Δ% (last bar)", justify="right")

    for md in results:
        if not md.bars:
            continue

        bars   = md.bars
        latest = bars[-1]
        decs   = 2 if latest.close > 1 else 6

        # % change of the last bar vs the one before it
        if len(bars) >= 2:
            prev   = bars[-2].close
            pct    = (latest.close - prev) / prev * 100 if prev else 0.0
            pct_s  = f"{'+' if pct >= 0 else ''}{pct:.2f}%"
            pcol   = _pct_color(pct)
        else:
            pct_s  = "—"
            pcol   = _GREY

        table.add_row(
            md.symbol,
            md.asset_type,
            md.exchange,
            md.timeframe,
            str(len(md)),
            _fmt_price(latest.close, decs),
            _fmt_price(max(b.high for b in bars), decs),
            _fmt_price(min(b.low  for b in bars), decs),
            f"[{pcol}]{pct_s}[/]",
        )

    console.print(table)
    console.print()
