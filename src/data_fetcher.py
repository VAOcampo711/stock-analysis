import sys
import time

import pandas as pd
import yfinance as yf
from yfinance.exceptions import YFInvalidPeriodError, YFRateLimitError


class StockDataFetcher:
    """Handles fetching stock data from Yahoo Finance via yfinance."""

    def __init__(self, retries: int = 2, retry_delay: float = 1.0):
        """
        Args:
            retries: Extra attempts when Yahoo rate-limits (``YFRateLimitError``), raises a
                transient transport error, or returns an empty frame under soft throttling.
            retry_delay: Seconds before the first retry; doubles on each further retry.
        """
        self.retries = max(0, retries)
        self.retry_delay = retry_delay

    def get_stock_data(self, symbol: str, period: str = "1y") -> pd.DataFrame:
        """
        Fetch stock data for a given symbol.

        Args:
            symbol: Stock ticker symbol (e.g., 'AAPL')
            period: Time period ('1d', '5d', '1mo', '3mo', '6mo', '1y', '2y', '5y', '10y', 'ytd', 'max')

        Returns:
            DataFrame with OHLCV data (rows missing ``Close`` dropped), or an empty DataFrame on failure.
        """
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                data = yf.Ticker(symbol).history(period=period)
                if "Close" in data.columns:
                    data = data.dropna(subset=["Close"])
                if not data.empty:
                    return data
                last_error = None
            except YFInvalidPeriodError as e:
                print(f"Error fetching data for {symbol}: {e}", file=sys.stderr)
                return pd.DataFrame()
            except (YFRateLimitError, OSError, RuntimeError) as e:
                last_error = e
            except Exception as e:
                print(f"Error fetching data for {symbol}: {e}", file=sys.stderr)
                return pd.DataFrame()

            if attempt < self.retries:
                time.sleep(self.retry_delay * 2 ** attempt)

        if last_error is not None:
            print(f"Error fetching data for {symbol}: {last_error}", file=sys.stderr)
        return pd.DataFrame()

    def get_multiple_stocks(self, symbols: list[str], period: str = "1y") -> dict[str, pd.DataFrame]:
        """Fetch data for multiple stocks."""
        return {symbol: self.get_stock_data(symbol, period) for symbol in symbols}
