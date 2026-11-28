import time
from typing import List

import pandas as pd
import yfinance as yf


class StockDataFetcher:
    """Handles fetching stock data from various sources"""

    def __init__(self, retries: int = 2, retry_delay: float = 1.0):
        """
        Args:
            retries: Extra attempts when Yahoo returns no data. Rate limiting (HTTP 429)
                comes back from yfinance as an empty frame rather than an error, so an
                empty result is worth retrying.
            retry_delay: Seconds before the first retry; doubles on each further retry.
        """
        self.retries = retries
        self.retry_delay = retry_delay

    def get_stock_data(self, symbol: str, period: str = "1y") -> pd.DataFrame:
        """
        Fetch stock data for a given symbol

        Args:
            symbol: Stock ticker symbol (e.g., 'AAPL')
            period: Time period ('1d', '5d', '1mo', '3mo', '6mo', '1y', '2y', '5y', '10y', 'ytd', 'max')

        Returns:
            DataFrame with OHLCV data, or an empty DataFrame if nothing could be fetched
        """
        data = pd.DataFrame()
        for attempt in range(self.retries + 1):
            try:
                data = yf.Ticker(symbol).history(period=period)
            except Exception as e:
                print(f"Error fetching data for {symbol}: {e}")
                return pd.DataFrame()
            if not data.empty:
                return data
            if attempt < self.retries:
                time.sleep(self.retry_delay * 2 ** attempt)
        return data

    def get_multiple_stocks(self, symbols: List[str], period: str = "1y") -> dict:
        """Fetch data for multiple stocks"""
        data = {}
        for symbol in symbols:
            data[symbol] = self.get_stock_data(symbol, period)
        return data

    def get_stock_info(self, symbol: str) -> dict:
        """Get basic stock information"""
        try:
            ticker = yf.Ticker(symbol)
            return ticker.info
        except Exception as e:
            print(f"Error fetching info for {symbol}: {e}")
            return {}
