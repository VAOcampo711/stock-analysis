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
import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from src.data_fetcher import StockDataFetcher
from src.indicators import add_indicators, returns_correlation
from src.visualiser import plot_candlestick, plot_correlation_heatmap, plot_technical_chart

PERIODS = ["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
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
    return parser.parse_args(argv)


def _prompt_symbol(default: str) -> str:
    while True:
        answer = input(f"Ticker symbol [{default}]: ").strip() or default
        if len(answer.split()) == 1:
            return answer
        print("  Enter one ticker here; add others at 'Compare with'.")


def _prompt_period(default: str) -> str:
    while True:
        answer = input(f"Period ({', '.join(PERIODS)}) [{default}]: ").strip().lower() or default
        if answer in PERIODS:
            return answer
        print(f"  '{answer}' isn't one of the periods listed.")


def prompt_for_args(args: argparse.Namespace) -> None:
    """Fill in symbol, period and comparison tickers from keyboard input (``--interactive``)."""
    raw_symbol = (args.symbol or "").strip()
    args.symbol = _prompt_symbol(raw_symbol.upper() if len(raw_symbol.split()) == 1 else "AAPL")
    args.period = _prompt_period(args.period)

    default_compare = " ".join(args.compare or [])
    if default_compare:
        prompt = f"Compare with (tickers separated by spaces, 'none' to clear) [{default_compare}]: "
    else:
        prompt = "Compare with (tickers separated by spaces, blank for none): "
    tokens = input(prompt).replace(",", " ").split()
    if not tokens:
        return
    if len(tokens) == 1 and tokens[0].lower() in {"none", "-"}:
        args.compare = []
    else:
        args.compare = tokens


def _safe_filename(name: str) -> str:
    """Sanitize a symbol into a portable filename component across macOS, Linux and Windows."""
    cleaned = re.sub(r"[^A-Za-z0-9._^=-]", "_", name).strip("._")
    return cleaned or "chart"


def _value(v: float, prefix: str = "") -> str:
    return "n/a (not enough data for this period)" if pd.isna(v) else f"{prefix}{v:,.2f}"


def _rsi_zone(rsi_val: float) -> str:
    if pd.isna(rsi_val):
        return ""
    if rsi_val > 70:
        return "  (overbought, >70)"
    if rsi_val < 30:
        return "  (oversold, <30)"
    return "  (neutral, 30-70)"


def _bollinger_text(lower: float, upper: float) -> str:
    if pd.isna(lower) or pd.isna(upper):
        return _value(float("nan"))
    return f"${lower:,.2f} to ${upper:,.2f}"


def _macd_text(macd_val: float, signal: float) -> str:
    if pd.isna(macd_val) or pd.isna(signal):
        return _value(float("nan"))
    if round(macd_val, 2) > round(signal, 2):
        relation = "above"
    elif round(macd_val, 2) < round(signal, 2):
        relation = "below"
    elif macd_val > signal:
        relation = "slightly above"
    elif macd_val < signal:
        relation = "slightly below"
    else:
        return f"{macd_val:,.2f}, at its signal line ({signal:,.2f})"
    return f"{macd_val:,.2f}, {relation} its signal line ({signal:,.2f})"


def _close_summary(data: pd.DataFrame) -> str:
    valid = data["Close"].dropna()
    if valid.empty:
        return _value(float("nan"))
    latest_close = valid.iloc[-1]
    if len(valid) < 2 or valid.iloc[0] == 0:
        return f"${latest_close:,.2f}"
    change = (latest_close / valid.iloc[0] - 1) * 100
    return f"${latest_close:,.2f}  ({change:+.1f}% over the period)"


def print_summary(symbol: str, data: pd.DataFrame) -> None:
    latest = data.iloc[-1]
    day_word = "day" if len(data) == 1 else "days"
    print(f"\n{symbol}: {len(data)} trading {day_word}, {data.index[0].date()} to {data.index[-1].date()}")
    print(f"  {'Close':<14}{_close_summary(data)}")
    for col in (c for c in data.columns if c.startswith(("SMA_", "EMA_"))):
        print(f"  {col.replace('_', ' '):<14}{_value(latest[col], '$')}")
    if "BB_lower" in data.columns and "BB_upper" in data.columns:
        print(f"  {'Bollinger':<14}{_bollinger_text(latest['BB_lower'], latest['BB_upper'])}")
    rsi_col = next((c for c in data.columns if c.startswith("RSI_")), None)
    if rsi_col:
        rsi_val = latest[rsi_col]
        print(f"  {rsi_col.replace('_', ' '):<14}{_value(rsi_val)}{_rsi_zone(rsi_val)}")
    if "MACD" in data.columns and "MACD_signal" in data.columns:
        print(f"  {'MACD':<14}{_macd_text(latest['MACD'], latest['MACD_signal'])}")


def compare_returns(fetcher: StockDataFetcher, symbol: str, data: pd.DataFrame,
                    tickers: list[str], period: str) -> Figure | None:
    """Print how ``symbol``'s daily returns correlate with ``tickers`` and return the heatmap.

    Returns None when there is nothing to compare: no ticker other than ``symbol``, no data,
    or too few overlapping trading days to compute a correlation.
    """
    others = [s for s in dict.fromkeys(s.strip().upper() for s in tickers if s.strip()) if s != symbol]
    if not others:
        return None
    print(f"\nFetching {', '.join(others)} for comparison...")
    stocks = {symbol: data, **fetcher.get_multiple_stocks(others, period)}
    missing = [s for s, df in stocks.items() if df.empty]
    if missing:
        print(f"  No data for {', '.join(missing)}; leaving them out.")
    if len(stocks) - len(missing) < 2:
        return None
    corr = returns_correlation(stocks)
    has_pair = any(
        pd.notna(corr.iloc[i, j])
        for i in range(len(corr))
        for j in range(i + 1, len(corr))
    )
    if not has_pair:
        print("  Not enough overlapping return data to compute correlations for this period.")
        return None
    print("\nCorrelation of daily returns:")
    print(corr.round(2).to_string())
    return plot_correlation_heatmap(corr)


def output_candlestick(data: pd.DataFrame, symbol: str, save_dir: Path | None) -> None:
    """Save the candlestick chart as HTML in ``save_dir``, or open it in the browser if that's None."""
    candles = plot_candlestick(data, symbol)
    if save_dir:
        path = save_dir / f"{_safe_filename(symbol)}_candlestick.html"
        candles.write_html(path)
        print(f"Saved {path}")
    else:
        candles.show()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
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
    symbol = (args.symbol or "").strip().upper() or "AAPL"
    print(f"Fetching {args.period} of data for {symbol}...")
    data = fetcher.get_stock_data(symbol, period=args.period)
    if data.empty:
        print(f"No data for {symbol}. Check the ticker, or wait a minute if Yahoo is rate limiting.",
              file=sys.stderr)
        return 1

    data = add_indicators(data)
    print_summary(symbol, data)
    figures = {f"{_safe_filename(symbol)}_technical": plot_technical_chart(data, symbol)}

    heatmap = compare_returns(fetcher, symbol, data, args.compare or [], args.period)
    if heatmap is not None:
        figures["correlation"] = heatmap

    if args.candlestick:
        output_candlestick(data, symbol, args.save)

    if args.save:
        for name, fig in figures.items():
            path = args.save / f"{name}.png"
            fig.savefig(path, dpi=150)
            plt.close(fig)
            print(f"Saved {path}")
    else:
        plt.show()
    return 0


if __name__ == "__main__":
    sys.exit(main())
