import io
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

import numpy as np
import pandas as pd
import yfinance as yf
from yfinance.exceptions import YFInvalidPeriodError, YFRateLimitError

from src.data_fetcher import StockDataFetcher


def _sample_ohlcv(rows: int = 5) -> pd.DataFrame:
    idx = pd.date_range("2026-01-02", periods=rows, freq="B", tz="America/New_York")
    return pd.DataFrame({
        "Open": np.linspace(100.0, 104.0, rows),
        "High": np.linspace(101.0, 105.0, rows),
        "Low": np.linspace(99.0, 103.0, rows),
        "Close": np.linspace(100.5, 104.5, rows),
        "Volume": np.full(rows, 1_000_000),
    }, index=idx)


class StockDataFetcherTests(unittest.TestCase):
    @patch("src.data_fetcher.time.sleep")
    @patch.object(yf.Ticker, "history")
    def test_returns_data_on_first_attempt_and_drops_nan_close_rows(self, mock_history, mock_sleep):
        df = _sample_ohlcv(4)
        df.iloc[-1, df.columns.get_loc("Close")] = float("nan")
        mock_history.return_value = df

        fetcher = StockDataFetcher(retries=2, retry_delay=0.5)
        result = fetcher.get_stock_data("AAPL", "5d")

        self.assertEqual(len(result), 3)
        self.assertFalse(result["Close"].isna().any())
        mock_history.assert_called_once_with(period="5d")
        mock_sleep.assert_not_called()

    @patch("src.data_fetcher.time.sleep")
    @patch.object(yf.Ticker, "history")
    def test_retries_on_rate_limit_error_and_succeeds(self, mock_history, mock_sleep):
        expected = _sample_ohlcv(3)
        mock_history.side_effect = [YFRateLimitError(), YFRateLimitError(), expected]

        fetcher = StockDataFetcher(retries=2, retry_delay=1.0)
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = fetcher.get_stock_data("AAPL", "5d")

        self.assertEqual(len(result), 3)
        self.assertEqual(mock_history.call_count, 3)
        self.assertEqual([c.args[0] for c in mock_sleep.call_args_list], [1.0, 2.0])
        self.assertEqual(stderr.getvalue(), "")

    @patch("src.data_fetcher.time.sleep")
    @patch.object(yf.Ticker, "history")
    def test_logs_to_stderr_after_exhausting_rate_limit_retries(self, mock_history, mock_sleep):
        mock_history.side_effect = YFRateLimitError()

        fetcher = StockDataFetcher(retries=2, retry_delay=0.25)
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = fetcher.get_stock_data("AAPL", "1y")

        self.assertTrue(result.empty)
        self.assertEqual(mock_history.call_count, 3)
        self.assertEqual(mock_sleep.call_count, 2)
        self.assertIn("Error fetching data for AAPL", stderr.getvalue())

    @patch("src.data_fetcher.time.sleep")
    @patch.object(yf.Ticker, "history")
    def test_does_not_retry_invalid_period_error(self, mock_history, mock_sleep):
        mock_history.side_effect = YFInvalidPeriodError("AAPL", "bad", "1d, 5d")

        fetcher = StockDataFetcher(retries=2, retry_delay=1.0)
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = fetcher.get_stock_data("AAPL", "bad")

        self.assertTrue(result.empty)
        mock_history.assert_called_once()
        mock_sleep.assert_not_called()
        self.assertIn("Error fetching data for AAPL", stderr.getvalue())

    @patch.object(yf.Ticker, "history")
    def test_get_multiple_stocks_returns_mapping(self, mock_history):
        mock_history.side_effect = [_sample_ohlcv(2), pd.DataFrame()]
        fetcher = StockDataFetcher(retries=0)

        result = fetcher.get_multiple_stocks(["AAPL", "BAD"], period="5d")

        self.assertEqual(set(result), {"AAPL", "BAD"})
        self.assertEqual(len(result["AAPL"]), 2)
        self.assertTrue(result["BAD"].empty)


if __name__ == "__main__":
    unittest.main()
