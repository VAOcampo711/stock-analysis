import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplconfig")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import main as cli_main
from src.data_fetcher import StockDataFetcher
from src.indicators import add_indicators


def _ohlcv(rows: int = 60) -> pd.DataFrame:
    idx = pd.date_range("2026-01-02", periods=rows, freq="B", tz="America/New_York")
    close = np.linspace(100.0, 130.0, rows)
    return pd.DataFrame({
        "Open": close - 0.5,
        "High": close + 1.0,
        "Low": close - 1.0,
        "Close": close,
        "Volume": np.full(rows, 1_000_000),
    }, index=idx)


class MainCliTests(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def test_prompt_for_args_defaults_and_clearing_compare(self):
        args = cli_main.parse_args(["--interactive", "--compare", "MSFT", "GOOGL"])
        with patch("builtins.input", side_effect=["", "", "none"]):
            cli_main.prompt_for_args(args)

        self.assertEqual(args.symbol, "AAPL")
        self.assertEqual(args.period, "1y")
        self.assertEqual(args.compare, [])

    def test_prompt_for_args_preserves_compare_default_on_blank(self):
        args = cli_main.parse_args(["tsla", "--interactive", "--period", "6mo", "--compare", "NVDA"])
        with patch("builtins.input", side_effect=["", "", ""]):
            cli_main.prompt_for_args(args)

        self.assertEqual(args.symbol, "TSLA")
        self.assertEqual(args.period, "6mo")
        self.assertEqual(args.compare, ["NVDA"])

    def test_safe_filename_sanitizes_separators_and_colons(self):
        self.assertEqual(cli_main._safe_filename("AAPL"), "AAPL")
        self.assertEqual(cli_main._safe_filename("BHP.AX"), "BHP.AX")
        self.assertEqual(cli_main._safe_filename("BTC-USD"), "BTC-USD")
        self.assertEqual(cli_main._safe_filename("^GSPC"), "^GSPC")
        self.assertEqual(cli_main._safe_filename("BRK/B"), "BRK_B")
        self.assertEqual(cli_main._safe_filename("NASDAQ:AAPL"), "NASDAQ_AAPL")

    def test_print_summary_handles_ema_ties_nan_and_single_day(self):
        data = add_indicators(_ohlcv(60), sma_lengths=(20,), ema_lengths=(12,))
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli_main.print_summary("AAPL", data)
        output = buf.getvalue()
        self.assertIn("SMA 20", output)
        self.assertIn("EMA 12", output)
        self.assertNotIn("3.56, below its signal line (3.56)", output)

        one_day = add_indicators(_ohlcv(1))
        buf_1d = io.StringIO()
        with redirect_stdout(buf_1d):
            cli_main.print_summary("AAPL", one_day)
        out_1d = buf_1d.getvalue()
        self.assertIn("1 trading day,", out_1d)
        self.assertNotIn("over the period", out_1d)
        self.assertIn("Bollinger     n/a (not enough data for this period)", out_1d)

    def test_compare_returns_skips_heatmap_on_insufficient_overlap(self):
        fetcher = StockDataFetcher(retries=0)
        one_day = _ohlcv(1)
        with patch.object(fetcher, "get_multiple_stocks", return_value={"MSFT": one_day}):
            buf = io.StringIO()
            with redirect_stdout(buf):
                fig = cli_main.compare_returns(fetcher, "AAPL", one_day, ["MSFT"], "1d")
        self.assertIsNone(fig)
        self.assertIn("Not enough overlapping return data", buf.getvalue())

    def test_main_saves_charts_and_closes_figures(self):
        sample = _ohlcv(60)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            with patch.object(StockDataFetcher, "get_stock_data", return_value=sample):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = cli_main.main(["BRK/B", "--compare", "MSFT", "--candlestick", "--save", str(out_dir)])

            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "BRK_B_technical.png").is_file())
            self.assertTrue((out_dir / "correlation.png").is_file())
            self.assertTrue((out_dir / "BRK_B_candlestick.html").is_file())
            self.assertEqual(plt.get_fignums(), [])


if __name__ == "__main__":
    unittest.main()
