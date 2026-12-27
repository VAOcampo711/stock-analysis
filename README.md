# Stock Analysis

A command-line tool that downloads a stock's daily price history from Yahoo Finance, works out common technical indicators and charts them. It can also compare how several stocks move together and draw an interactive candlestick chart.

![Example chart for AAPL](docs/example-chart.png)

## Requirements

- **Python 3.12 or 3.13.** Python 3.14 won't work yet: `pandas-ta` needs `numba`, which has no 3.14 builds at the pinned version.
- An internet connection (data comes from Yahoo Finance).

## Setup

```bash
git clone https://github.com/VAOcampo711/stock-analysis.git
cd stock-analysis
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

If `python3 --version` shows something other than 3.12 or 3.13, create the environment with that version explicitly, e.g. `python3.13 -m venv .venv`.

## Usage

Run commands from the project folder, with the virtual environment activated.

The easiest way is interactive mode, which asks three questions:

```text
$ python main.py --interactive
Ticker symbol [AAPL]: tsla
Period (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max) [1y]:
Compare with (tickers separated by spaces, blank for none): msft nvda
```

Press Enter to accept the default shown in brackets. Leave "Compare with" blank to skip the comparison.

You can also pass everything on the command line:

| Command | What it does |
|---|---|
| `python main.py TSLA` | Last year of TSLA |
| `python main.py TSLA --period 6mo` | A different time range |
| `python main.py AAPL --compare MSFT GOOGL` | Adds a heatmap of how the stocks' daily returns correlate |
| `python main.py AAPL --candlestick` | Adds an interactive candlestick chart in your browser |
| `python main.py AAPL --save charts` | Saves charts as files in `charts/` instead of opening windows |
| `python main.py --help` | All options |

Options can be combined, e.g. `python main.py --interactive --candlestick`. Chart windows stay open until you close them, and the program finishes after that.

Ticker symbols are Yahoo Finance's: US stocks use their usual symbol (`AAPL`), while other exchanges need a suffix (e.g. `BHP.AX` for the ASX, `SHEL.L` for London).

### Output

The terminal shows a summary of the latest values:

```text
AAPL: 251 trading days, 2025-11-28 to 2026-11-27
  Close         $358.54  (+29.0% over the period)
  SMA 20        $349.04
  SMA 50        $343.27
  Bollinger     $335.75 to $362.32
  RSI 14        60.35  (neutral, 30-70)
  MACD          3.44, above its signal line (3.21)
```

| Indicator | What it shows |
|---|---|
| **SMA 20 / SMA 50** | Average closing price over the last 20 and 50 trading days, which smooths out daily noise |
| **Bollinger Bands** | A band two standard deviations either side of the 20-day average; it widens when the price is volatile |
| **RSI 14** | Momentum on a 0–100 scale. Above 70 is conventionally "overbought", below 30 "oversold" |
| **MACD** | The gap between a fast and a slow moving average. Crossing above or below its signal line marks a change in momentum |

Indicators that need more history than the chosen period (e.g. SMA 50 on a 1-month period) are shown as "n/a" and left off the chart.

## Using PyCharm

1. Open the project folder in PyCharm.
2. Set the interpreter to the project's virtual environment: **Settings → Project → Python Interpreter → Add Interpreter → Add Local Interpreter → Existing**, then choose `.venv/bin/python` (Windows: `.venv\Scripts\python.exe`).
3. Pick a run configuration from the dropdown at the top right:
   - **Choose stock**: asks the three questions in the Run panel, then shows the charts.
   - **Choose stock + candlestick (browser)**: also opens the interactive chart.
   - **Choose stock, save charts to charts/**: saves files instead of opening windows.

The run configurations expect the project folder to be named `stock-analysis` (the default when cloning). If you cloned it under another name, select the project's module in each configuration's settings.

## Troubleshooting

- **"possibly delisted; no price data found"** usually means Yahoo is rate-limiting you, not that the ticker is wrong. The tool retries automatically; if it still fails, wait a minute and try again.
- **`Numba needs NumPy 2.2 or less`**: something upgraded NumPy. Run `pip install -r requirements.txt` again to restore the pinned version.
- Prices are always labelled `$`, even for stocks that trade in other currencies.

## Project layout

```text
main.py               command-line entry point
src/data_fetcher.py   downloads price history from Yahoo Finance (via yfinance)
src/indicators.py     moving averages, RSI, MACD, Bollinger Bands, return correlation
src/visualiser.py     matplotlib, seaborn and plotly charts
```

## Disclaimer

Data comes from Yahoo Finance through the unofficial [yfinance](https://github.com/ranaroussi/yfinance) library and is intended for personal and educational use. Nothing this tool shows is financial advice.
