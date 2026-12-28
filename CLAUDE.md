# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

Small stock-analysis tool on Yahoo Finance data: fetch → technical indicators → charts, driven by a CLI in `main.py`. Offline unit tests live in `tests/` (runnable with stdlib `unittest` or `pytest`), and tool settings live in `pyproject.toml`.

## Commands

- Python 3.13 virtualenv at `.venv/` (PyCharm uses it as the project SDK). Install: `.venv/bin/pip install -r requirements.txt`
- Run from the repo root, because imports are written `from src.<module> import ...`:
  `.venv/bin/python main.py [SYMBOL] [--period 1y] [--compare SYM ...] [--candlestick] [--save DIR] [--interactive]`
- `--interactive` prompts on stdin for symbol, period and comparison tickers, using any command-line values as the bracketed defaults (`AAPL` if no symbol was given; type `none` to clear a defaulted `--compare` list). EOF or Ctrl-C cancels with exit code 1. To test it without a keyboard, pipe the answers in: `printf 'msft\n6mo\nnvda\n' | .venv/bin/python main.py -i --save /tmp/out`.
- Without `--save`, matplotlib windows open and the script blocks until they're closed, and `--candlestick` opens a browser. `--save DIR` switches to the non-interactive Agg backend, writes PNGs (plus candlestick HTML) and closes figures after saving. Use it for headless runs and for checking chart output.
- PyCharm run configurations for common invocations live in `.run/*.run.xml` (tracked in git; `.idea/` is not). They all run `main.py` from `$PROJECT_DIR$` with the project interpreter, differing only in `PARAMETERS`. The user's main entry point is "Choose stock" (`--interactive`). PyCharm is usually open on this project and keeps run configs in memory. If it saves after an external edit (e.g. the user clicks Apply in Edit Configurations), it writes its stale copy back under `<config name>.run.xml` and can delete the edited file. After editing `.run/` files, re-check the directory and have the user run File → Reload All from Disk. Add a new one by copying an existing file and changing `name` and `PARAMETERS`.
- The user is on PyCharm's free version, so don't rely on Pro features (coverage runs, database tools, remote interpreters) in run configs or docs. Pro adds a `PythonCoverageRunConfigurationExtension` line to run configs; leave it out.
- Tests: `.venv/bin/python -m unittest discover -s tests -v` (all offline; `StockDataFetcher` tests mock `yfinance`).
- CI: `.github/workflows/tests.yml` runs that same command on Python 3.12 and 3.13 for pushes to `main` and for pull requests. Keep its version matrix in step with `requires-python` in `pyproject.toml`.

## Architecture

`src/data_fetcher.py` → `src/indicators.py` → `src/visualiser.py`, wired together in `main.py`.

- **`StockDataFetcher`** wraps `yfinance.Ticker.history()`, drops rows missing `Close` (such as dividend-only rows), and never raises. Failures return an empty `DataFrame`, so callers check `.empty`. Rate-limit errors (`YFRateLimitError`), transient transport errors and empty results are retried with exponential backoff (yfinance 0.2.65 raises `YFRateLimitError` on HTTP 429, and soft throttling can still return an empty frame with `possibly delisted; no price data found`—that log line does **not** necessarily mean the ticker is invalid). Frames have a tz-aware `DatetimeIndex` and columns `Open, High, Low, Close, Volume, Dividends, Stock Splits`, with prices split/dividend-adjusted.
- **`indicators`** wraps pandas-ta and renames outputs to stable column names: `SMA_<n>`, `EMA_<n>`, `RSI_<n>`, `MACD`, `MACD_signal`, `MACD_hist`, `BB_lower`, `BB_middle`, `BB_upper`. `visualiser` and `main.py` locate columns by these exact names and prefixes, so renaming one means updating both. Input shorter than an indicator's window yields an all-NaN column, not an error. `returns_correlation` strips timezones, normalises and deduplicates dates, and aligns pairs on their shared trading dates so tickers from different exchanges or calendars (e.g. 5-day equities vs 7-day crypto) compare over matching intervals.
- **`visualiser`** functions return figures (matplotlib `Figure` or plotly `go.Figure`) and never display them; the caller shows or saves (and closes) them. Panels and legend entries for indicators that are entirely NaN are omitted. Colours are module constants from a colourblind-validated palette: categorical slots are assigned in fixed order, and up/down is blue/red rather than green/red.

## pandas-ta 0.4.71b0 gotchas

- It pins `numba==0.61.2`, which requires `numpy<2.3`, hence `numpy==2.2.6`. Bumping numpy alone makes `import pandas_ta` fail with `Numba needs NumPy 2.2 or less`.
- Its functions take `**kwargs`, which silently swallow wrong parameter names. Check `inspect.signature(ta.<fn>)` before passing new arguments. For example, `bbands` takes `lower_std`/`upper_std`, not `std`.
- `bbands` defaults to the sample standard deviation (`ddof=1`), and `ddof` only takes effect with `talib=False`. The code passes `ddof=0` to match the standard Bollinger definition.
- `rsi` emits warm-up values from row 1, so `indicators.rsi` masks the first `length` rows.
- `macd` swaps `fast` and `slow` internally when `fast > slow`, so `indicators.macd` matches output columns by prefix (`MACD_`, `MACDs_`, `MACDh_`) rather than assuming parameter order.
- Functions return `None` when the input is shorter than the window. The wrappers convert that to NaN.

## Conventions

- Whenever making code changes, update `claude_wip/COMMIT_MSG.txt` with a ready-to-use commit message describing the changes.
- This is a personal project, so keep `README.md` short and in the owner's voice: what the tool does and how to run it, not a tutorial or a step-by-step guide for people cloning it. When CLI options, run configurations, supported Python versions or indicator behaviour change, update its Usage, Setup and Indicators sections to match. `docs/example-chart.png` is a `--save` output of `plot_technical_chart`.
- Use `.iloc` for positional access on price Series (`series[-1]` on a `DatetimeIndex` is deprecated in pandas).
- The module name uses British spelling, `visualiser`.
