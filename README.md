# Stock Analysis

My command-line tool for looking at stocks. It pulls daily price history from Yahoo Finance, works out a few technical indicators and charts them. It can also compare how several stocks move together and open an interactive candlestick chart.

![AAPL price, RSI and MACD over a year](docs/example-chart.png)

## Usage

`python main.py --interactive` asks for a ticker, a period and any tickers to compare with. Everything can also go on the command line:

| Command | Result |
|---|---|
| `python main.py TSLA` | Last year of TSLA |
| `python main.py TSLA --period 6mo` | A different time range |
| `python main.py AAPL --compare MSFT GOOGL` | Adds a heatmap of how the daily returns correlate |
| `python main.py AAPL --candlestick` | Adds a candlestick chart in the browser |
| `python main.py AAPL --save charts` | Saves the charts to `charts/` instead of opening windows |

Options combine, and `--help` lists them all. Tickers are Yahoo Finance's, so exchanges outside the US need a suffix (`BHP.AX` for the ASX, `SHEL.L` for London).

Each run also prints the latest values:

```text
AAPL: 251 trading days, 2025-11-28 to 2026-11-27
  Close         $358.54  (+29.0% over the period)
  SMA 20        $349.04
  SMA 50        $343.27
  Bollinger     $335.75 to $362.32
  RSI 14        60.35  (neutral, 30-70)
  MACD          3.44, above its signal line (3.21)
```

## Indicators

- SMA over 20 and 50 days
- Bollinger Bands: 20 days, 2 standard deviations
- RSI over 14 days
- MACD 12/26/9

Any that need more history than the chosen period show as "n/a" and are left off the chart.

## Setup

Needs Python 3.12 or 3.13. 3.14 doesn't work yet, because `pandas-ta` needs `numba`, which has no 3.14 builds at the pinned version.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The PyCharm run configurations in `.run/` work in the free version:

- **Choose stock**: interactive mode
- **Choose stock + candlestick (browser)**: also opens the candlestick chart
- **Choose stock, save charts to charts/**: saves files instead of opening windows

## Notes

- "possibly delisted; no price data found" usually means Yahoo is rate-limiting, not that the ticker is wrong. Failed requests are retried; if it still fails, it normally works again after a minute.
- NumPy has to stay on the pinned version. A newer one breaks `pandas-ta` with `Numba needs NumPy 2.2 or less`.
- Prices are always labelled `$`, even for stocks that trade in other currencies.

## Layout

```text
main.py               command-line entry point
src/data_fetcher.py   downloads price history (via yfinance)
src/indicators.py     moving averages, RSI, MACD, Bollinger Bands, return correlation
src/visualiser.py     matplotlib, seaborn and plotly charts
tests/                offline unit tests
```

Data comes through the unofficial [yfinance](https://github.com/ranaroussi/yfinance) library. This is a personal project, not financial advice.
