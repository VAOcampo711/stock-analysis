"""Technical indicators for OHLCV DataFrames returned by StockDataFetcher.

Thin wrappers over pandas-ta that:
- rename outputs to stable column names (pandas-ta embeds every parameter in its
  names, e.g. ``BBL_20_2.0_2.0``), so downstream code doesn't depend on settings;
- return all-NaN results instead of ``None`` when the input is shorter than the
  indicator window (pandas-ta returns ``None`` in that case).

Column names produced by ``add_indicators``:
    SMA_<n>, EMA_<n>, RSI_<n>, MACD, MACD_signal, MACD_hist,
    BB_lower, BB_middle, BB_upper
"""
from collections.abc import Iterable

import pandas as pd
import pandas_ta as ta


def _nan_series(index: pd.Index, name: str) -> pd.Series:
    return pd.Series(float("nan"), index=index, name=name)


def sma(close: pd.Series, length: int = 20) -> pd.Series:
    """Simple moving average."""
    name = f"SMA_{length}"
    result = ta.sma(close, length=length)
    return _nan_series(close.index, name) if result is None else result.rename(name)


def ema(close: pd.Series, length: int = 20) -> pd.Series:
    """Exponential moving average."""
    name = f"EMA_{length}"
    result = ta.ema(close, length=length)
    return _nan_series(close.index, name) if result is None else result.rename(name)


def rsi(close: pd.Series, length: int = 14) -> pd.Series:
    """Relative Strength Index (0-100). Above 70 is conventionally overbought, below 30 oversold.

    The first ``length`` rows are NaN. pandas-ta emits warm-up values from row 1 (e.g. 0.0
    or 100.0 after a few one-directional days), which aren't meaningful.
    """
    name = f"RSI_{length}"
    result = ta.rsi(close, length=length)
    if result is None:
        return _nan_series(close.index, name)
    result = result.rename(name)
    result.iloc[:length] = float("nan")
    return result


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    """MACD line, signal line and histogram (MACD minus signal)."""
    columns = ["MACD", "MACD_signal", "MACD_hist"]
    result = ta.macd(close, fast=fast, slow=slow, signal=signal)
    if result is None:
        return pd.DataFrame(float("nan"), index=close.index, columns=columns)
    # Match by prefix: pandas-ta swaps fast/slow when fast > slow, changing the suffix order.
    rename = {}
    for col in result.columns:
        for prefix, new in (("MACD_", "MACD"), ("MACDs_", "MACD_signal"), ("MACDh_", "MACD_hist")):
            if col.startswith(prefix):
                rename[col] = new
    return result.rename(columns=rename)[columns]


def bollinger_bands(close: pd.Series, length: int = 20, std: float = 2.0) -> pd.DataFrame:
    """Bollinger Bands: a moving average with bands ``std`` standard deviations above and below.

    Uses the population standard deviation (ddof=0), as in Bollinger's definition and most
    charting sites; pandas-ta 0.4.x defaults to the sample deviation, ~2.6% wider at length 20.
    """
    columns = ["BB_lower", "BB_middle", "BB_upper"]
    # pandas-ta 0.4.x takes lower_std/upper_std; a `std=` kwarg is silently ignored.
    # ddof only applies with talib=False.
    result = ta.bbands(close, length=length, lower_std=std, upper_std=std, ddof=0, talib=False)
    if result is None:
        return pd.DataFrame(float("nan"), index=close.index, columns=columns)
    # Match by prefix rather than full name: pandas-ta's suffix format has changed between versions.
    rename = {}
    for col in result.columns:
        for prefix, new in (("BBL_", "BB_lower"), ("BBM_", "BB_middle"), ("BBU_", "BB_upper")):
            if col.startswith(prefix):
                rename[col] = new
    return result.rename(columns=rename)[columns]


def add_indicators(
    data: pd.DataFrame,
    sma_lengths: Iterable[int] = (20, 50),
    ema_lengths: Iterable[int] = (),
    rsi_length: int = 14,
    macd_params: tuple[int, int, int] | None = (12, 26, 9),
    bbands_length: int = 20,
    bbands_std: float = 2.0,
) -> pd.DataFrame:
    """Return a copy of ``data`` with indicator columns added, computed from ``Close``.

    Early rows are NaN until each indicator's window fills (e.g. SMA_50 needs 50 rows).
    Calling ``add_indicators`` again overwrites existing indicator columns cleanly.
    """
    out = data.copy()
    close = out["Close"]
    for n in sma_lengths:
        out[f"SMA_{n}"] = sma(close, n)
    for n in ema_lengths:
        out[f"EMA_{n}"] = ema(close, n)
    if rsi_length:
        out[f"RSI_{rsi_length}"] = rsi(close, rsi_length)
    if macd_params:
        out = out.assign(**macd(close, *macd_params))
    if bbands_length:
        out = out.assign(**bollinger_bands(close, bbands_length, bbands_std))
    return out


def daily_returns(close: pd.Series) -> pd.Series:
    """Fractional day-over-day change in price (0.01 = +1%)."""
    return close.pct_change(fill_method=None)


def _extract_daily_closes(stocks: dict[str, pd.DataFrame]) -> dict[str, pd.Series]:
    closes: dict[str, pd.Series] = {}
    for symbol, df in stocks.items():
        if df.empty or "Close" not in df.columns:
            continue
        close = df["Close"].dropna().copy()
        if close.empty:
            continue
        if close.index.tz is not None:
            close.index = close.index.tz_localize(None)
        close.index = close.index.normalize()
        closes[symbol] = close[~close.index.duplicated(keep="last")].sort_index()
    return closes


def returns_correlation(stocks: dict[str, pd.DataFrame], min_periods: int = 3) -> pd.DataFrame:
    """Correlation matrix of daily returns across symbols.

    ``stocks`` is the dict returned by ``StockDataFetcher.get_multiple_stocks``. Empty
    frames (failed fetches) are skipped. Indexes are reduced to calendar dates,
    deduplicated, and aligned pairwise so tickers from different exchanges or trading
    calendars (e.g. 5-day equities vs 7-day crypto) are compared over matching intervals.
    """
    closes = _extract_daily_closes(stocks)
    symbols = list(closes)
    corr = pd.DataFrame(float("nan"), index=symbols, columns=symbols)
    for i, sym_a in enumerate(symbols):
        if len(closes[sym_a]) > min_periods:
            corr.loc[sym_a, sym_a] = 1.0
        for sym_b in symbols[i + 1:]:
            pair = pd.concat([closes[sym_a], closes[sym_b]], axis=1, join="inner")
            if len(pair) <= min_periods:
                continue
            rets = pair.pct_change(fill_method=None).iloc[1:]
            value = rets.iloc[:, 0].corr(rets.iloc[:, 1], min_periods=min_periods)
            corr.loc[sym_a, sym_b] = value
            corr.loc[sym_b, sym_a] = value
    return corr
