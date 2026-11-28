# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

Small stock-analysis tool on Yahoo Finance data: fetch → technical indicators → charts, driven by a CLI in `main.py`. The `analysis/` and `tests/` directories are empty (so git doesn't track them). There is no test runner or linter configured.

## Commands

- Python 3.13 virtualenv at `.venv/` (PyCharm uses it as the project SDK). Install: `.venv/bin/pip install -r requirements.txt`
- Run from the repo root, because imports are written `from src.<module> import ...`:
  `.venv/bin/python main.py [SYMBOL] [--period 1y] [--compare SYM ...] [--candlestick] [--save DIR] [--interactive]`
- `--interactive` prompts on stdin for symbol, period and comparison tickers, using any command-line values as the bracketed defaults. EOF or Ctrl-C cancels with exit code 1. To test it without a keyboard, pipe the answers in: `printf 'msft\n6mo\nnvda\n' | .venv/bin/python main.py -i --save /tmp/out`.
- Without `--save`, matplotlib windows open and the script blocks until they're closed, and `--candlestick` opens a browser. `--save DIR` switches to the non-interactive Agg backend and writes PNGs (plus candlestick HTML) instead. Use it for headless runs and for checking chart output.
- PyCharm run configurations for common invocations live in `.run/*.run.xml` (tracked in git; `.idea/` is not). They all run `main.py` from `$PROJECT_DIR$` with the project interpreter, differing only in `PARAMETERS`. The user's main entry point is "Choose stock" (`--interactive`). PyCharm is usually open on this project and keeps run configs in memory. If it saves after an external edit (e.g. the user clicks Apply in Edit Configurations), it writes its stale copy back under `<config name>.run.xml` and can delete the edited file. After editing `.run/` files, re-check the directory and have the user run File → Reload All from Disk. Add a new one by copying an existing file and changing `name` and `PARAMETERS`.
- Tests: none yet. `pytest` is not in `requirements.txt` or the venv.

## Architecture

`src/data_fetcher.py` → `src/indicators.py` → `src/visualiser.py`, wired together in `main.py`.

- **`StockDataFetcher`** wraps `yfinance.Ticker.history()` and never raises. Failures return an empty `DataFrame` (`{}` from `get_stock_info`), so callers check `.empty`. Empty results are retried with exponential backoff, because yfinance reports Yahoo rate limiting (HTTP 429) as an empty frame plus the log line `possibly delisted; no price data found`. That message does **not** mean the ticker is invalid. Frames have a tz-aware `DatetimeIndex` and columns `Open, High, Low, Close, Volume, Dividends, Stock Splits`, with prices split/dividend-adjusted.
- **`indicators`** wraps pandas-ta and renames outputs to stable column names: `SMA_<n>`, `EMA_<n>`, `RSI_<n>`, `MACD`, `MACD_signal`, `MACD_hist`, `BB_lower`, `BB_middle`, `BB_upper`. `visualiser` and `main.py` locate columns by these exact names and prefixes, so renaming one means updating both. Input shorter than an indicator's window yields an all-NaN column, not an error. `returns_correlation` strips timezones and normalises to dates so tickers from different exchanges align.
- **`visualiser`** functions return figures (matplotlib `Figure` or plotly `go.Figure`) and never display them; the caller shows or saves them. Panels and legend entries for indicators that are entirely NaN are omitted. Colours are module constants from a colourblind-validated palette: categorical slots are assigned in fixed order, and up/down is blue/red rather than green/red.

## pandas-ta 0.4.71b0 gotchas

- It pins `numba==0.61.2`, which requires `numpy<2.3`, hence `numpy==2.2.6`. Bumping numpy alone makes `import pandas_ta` fail with `Numba needs NumPy 2.2 or less`.
- Its functions take `**kwargs`, which silently swallow wrong parameter names. Check `inspect.signature(ta.<fn>)` before passing new arguments. For example, `bbands` takes `lower_std`/`upper_std`, not `std`.
- `bbands` defaults to the sample standard deviation (`ddof=1`), and `ddof` only takes effect with `talib=False`. The code passes `ddof=0` to match the standard Bollinger definition.
- `rsi` emits warm-up values from row 1, so `indicators.rsi` masks the first `length` rows.
- Functions return `None` when the input is shorter than the window. The wrappers convert that to NaN.

## Conventions

- `README.md` is the guide for people cloning the repo from GitHub. When CLI options, run configurations, supported Python versions or indicator behaviour change, update its Usage, PyCharm and Requirements sections to match. `docs/example-chart.png` is a `--save` output of `plot_technical_chart`.

- Use `.iloc` for positional access on price Series (`series[-1]` on a `DatetimeIndex` is deprecated in pandas).
- The module name uses British spelling, `visualiser`.
