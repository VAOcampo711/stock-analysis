import os
import unittest

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplconfig")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.indicators import add_indicators, returns_correlation
from src.visualiser import (
    DOWN_COLOR,
    UP_COLOR,
    plot_candlestick,
    plot_correlation_heatmap,
    plot_technical_chart,
)


def _ohlcv(rows: int = 60, freq: str = "B") -> pd.DataFrame:
    idx = pd.date_range("2026-01-02", periods=rows, freq=freq, tz="America/New_York")
    close = 150.0 + np.arange(rows, dtype=float) + 2.0 * np.sin(np.arange(rows, dtype=float))
    return pd.DataFrame({
        "Open": close - 0.5,
        "High": close + 1.0,
        "Low": close - 1.0,
        "Close": close,
        "Volume": np.full(rows, 1_000_000),
    }, index=idx)


class VisualiserTests(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def test_plot_technical_chart_includes_sma_and_ema_overlays(self):
        data = add_indicators(_ohlcv(60), sma_lengths=(20,), ema_lengths=(12,))
        fig = plot_technical_chart(data, "AAPL")

        self.assertEqual(len(fig.axes), 3)
        labels = fig.axes[0].get_legend_handles_labels()[1]
        self.assertIn("SMA 20", labels)
        self.assertIn("EMA 12", labels)
        self.assertIn("Bollinger Bands", labels)

    def test_plot_technical_chart_single_day_and_missing_macd_hist(self):
        one_day = add_indicators(_ohlcv(1))
        fig_1d = plot_technical_chart(one_day, "AAPL")
        self.assertEqual(len(fig_1d.axes), 1)
        # Ensure generous top margin on 1-panel charts so the title isn't clipped
        self.assertLess(fig_1d.axes[0].get_position().y1, 0.86)

        custom = _ohlcv(40)
        custom["MACD"] = np.linspace(-1.0, 1.0, 40)
        fig_custom = plot_technical_chart(custom, "AAPL")
        self.assertEqual(len(fig_custom.axes), 2)

    def test_plot_empty_dataframe_raises(self):
        with self.assertRaises(ValueError):
            plot_technical_chart(pd.DataFrame(), "AAPL")
        with self.assertRaises(ValueError):
            plot_candlestick(pd.DataFrame(), "AAPL")

    def test_plot_correlation_heatmap(self):
        corr = returns_correlation({"AAPL": _ohlcv(20), "MSFT": _ohlcv(20)})
        fig = plot_correlation_heatmap(corr)
        self.assertGreaterEqual(len(fig.axes), 1)

    def test_plot_candlestick_colors_and_weekend_rangebreaks(self):
        weekday_data = add_indicators(
            _ohlcv(80, freq="B"),
            sma_lengths=(5, 10, 15, 20),
            ema_lengths=(8, 12, 26),
        )
        fig_eq = plot_candlestick(weekday_data, "AAPL")
        overlay_traces = fig_eq.data[1:]
        self.assertEqual(len(overlay_traces), 7)
        for trace in overlay_traces:
            self.assertNotIn(trace.line.color, (UP_COLOR, DOWN_COLOR))
        self.assertTrue(fig_eq.layout.xaxis.rangebreaks)

        crypto_data = add_indicators(_ohlcv(30, freq="D"), sma_lengths=(10,))
        fig_crypto = plot_candlestick(crypto_data, "BTC-USD")
        self.assertFalse(fig_crypto.layout.xaxis.rangebreaks)


if __name__ == "__main__":
    unittest.main()
