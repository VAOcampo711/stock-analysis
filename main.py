"""Fetch a stock's price history, compute technical indicators and chart them.

Examples:
    python main.py --interactive                 # asks for symbol, period and comparison tickers
    python main.py                               # AAPL, last year
    python main.py TSLA --period 6mo
    python main.py AAPL --compare MSFT GOOGL AMZN   # adds a return-correlation heatmap
    python main.py AAPL --candlestick            # interactive chart in the browser
    python main.py AAPL --save charts            # write image files instead of opening windows
"""
import argparse
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from src.data_fetcher import StockDataFetcher
from src.indicators import add_indicators, returns_correlation
from src.visualiser import plot_candlestick, plot_correlation_heatmap, plot_technical_chart

PERIODS = ["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Chart a stock with moving averages, Bollinger Bands, RSI and MACD.")
    parser.add_argument("symbol", nargs="?", help="ticker symbol (default: AAPL)")
    parser.add_argument("-i", "--interactive", action="store_true",
                        help="ask for symbol, period and comparison tickers; "
                             "values given on the command line become the defaults")
    parser.add_argument("--period", default="1y", choices=PERIODS, help="history to fetch (default: 1y)")
    parser.add_argument("--compare", nargs="+", metavar="SYMBOL",
                        help="also chart how daily returns correlate with these tickers")
    parser.add_argument("--candlestick", action="store_true",
                        help="also open an interactive candlestick chart in the browser")
    parser.add_argument("--save", metavar="DIR", type=Path,
                        help="save charts into DIR instead of opening windows")
    return parser.parse_args()


def prompt_for_args(args: argparse.Namespace) -> None:
    """Fill in symbol, period and comparison tickers from keyboard input (``--interactive``)."""
    while True:
        default = f" [{args.symbol.upper()}]" if args.symbol else ""
        answer = input(f"Ticker symbol{default}: ").strip() or args.symbol or ""
        if len(answer.split()) == 1:
            args.symbol = answer
            break
        if answer:
            print("  Enter one ticker here; add others at 'Compare with'.")

    while True:
        answer = input(f"Period ({', '.join(PERIODS)}) [{args.period}]: ").strip().lower() or args.period
        if answer in PERIODS:
            args.period = answer
            break
        print(f"  '{answer}' isn't one of the periods listed.")

    default = " ".join(args.compare or [])
    hint = f" [{default}]" if default else ""
    answer = input(f"Compare with (tickers separated by spaces, blank for none){hint}: ")
    args.compare = answer.replace(",", " ").split() or args.compare


def _value(v: float, prefix: str = "") -> str:
    return "n/a (not enough data for this period)" if pd.isna(v) else f"{prefix}{v:,.2f}"


def print_summary(symbol: str, data: pd.DataFrame) -> None:
    latest = data.iloc[-1]
    change = (latest["Close"] / data["Close"].iloc[0] - 1) * 100
    print(f"\n{symbol}: {len(data)} trading days, {data.index[0].date()} to {data.index[-1].date()}")
    print(f"  {'Close':<14}${latest['Close']:,.2f}  ({change:+.1f}% over the period)")
    for col in (c for c in data.columns if c.startswith("SMA_")):
        print(f"  {col.replace('_', ' '):<14}{_value(latest[col], '$')}")
    if "BB_lower" in data.columns:
        bands = "n/a" if pd.isna(latest["BB_lower"]) else \
            f"${latest['BB_lower']:,.2f} to ${latest['BB_upper']:,.2f}"
        print(f"  {'Bollinger':<14}{bands}")
    rsi_col = next((c for c in data.columns if c.startswith("RSI_")), None)
    if rsi_col:
        rsi = latest[rsi_col]
        zone = "" if pd.isna(rsi) else \
            "  (overbought, >70)" if rsi > 70 else "  (oversold, <30)" if rsi < 30 else "  (neutral, 30-70)"
        print(f"  {rsi_col.replace('_', ' '):<14}{_value(rsi)}{zone}")
    if "MACD" in data.columns and not pd.isna(latest["MACD_signal"]):
        side = "above" if latest["MACD"] > latest["MACD_signal"] else "below"
        print(f"  {'MACD':<14}{latest['MACD']:,.2f}, {side} its signal line ({latest['MACD_signal']:,.2f})")


def main() -> int:
    args = parse_args()
    if args.interactive:
        try:
            prompt_for_args(args)
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")
            return 1
    if args.save:
        plt.switch_backend("Agg")
        args.save.mkdir(parents=True, exist_ok=True)

    fetcher = StockDataFetcher()
    symbol = (args.symbol or "AAPL").upper()
    print(f"Fetching {args.period} of data for {symbol}...")
    data = fetcher.get_stock_data(symbol, period=args.period)
    if data.empty:
        print(f"No data for {symbol}. Check the ticker, or wait a minute if Yahoo is rate limiting.")
        return 1

    data = add_indicators(data)
    print_summary(symbol, data)
    figures = {f"{symbol}_technical": plot_technical_chart(data, symbol)}

    if args.compare:
        others = [s.upper() for s in args.compare if s.upper() != symbol]
        print(f"\nFetching {', '.join(others)} for comparison...")
        stocks = {symbol: data, **fetcher.get_multiple_stocks(others, args.period)}
        missing = [s for s, df in stocks.items() if df.empty]
        if missing:
            print(f"  No data for {', '.join(missing)}; leaving them out.")
        if len(stocks) - len(missing) >= 2:
            corr = returns_correlation(stocks)
            print("\nCorrelation of daily returns:")
            print(corr.round(2).to_string())
            figures["correlation"] = plot_correlation_heatmap(corr)

    if args.candlestick:
        candles = plot_candlestick(data, symbol)
        if args.save:
            path = args.save / f"{symbol}_candlestick.html"
            candles.write_html(path)
            print(f"Saved {path}")
        else:
            candles.show()

    if args.save:
        for name, fig in figures.items():
            path = args.save / f"{name}.png"
            fig.savefig(path, dpi=150)
            print(f"Saved {path}")
    else:
        plt.show()
    return 0


if __name__ == "__main__":
    sys.exit(main())
