import unittest

import numpy as np
import pandas as pd

from src.indicators import (
    add_indicators,
    bollinger_bands,
    daily_returns,
    ema,
    macd,
    returns_correlation,
    rsi,
    sma,
)


def _price_frame(rows: int = 60, tz: str | None = "America/New_York") -> pd.DataFrame:
    idx = pd.date_range("2026-01-02", periods=rows, freq="B", tz=tz)
    close = 100.0 + np.arange(rows, dtype=float) + 3.0 * np.sin(np.arange(rows, dtype=float) / 3.0)
    return pd.DataFrame({
        "Open": close - 0.5,
        "High": close + 1.0,
        "Low": close - 1.0,
        "Close": close,
        "Volume": np.full(rows, 500_000),
    }, index=idx)


class IndicatorsTests(unittest.TestCase):
    def test_short_inputs_return_all_nan_with_stable_names(self):
        short = _price_frame(5)["Close"]

        self.assertTrue(sma(short, 20).isna().all())
        self.assertEqual(sma(short, 20).name, "SMA_20")
        self.assertTrue(ema(short, 20).isna().all())
        self.assertEqual(ema(short, 20).name, "EMA_20")
        self.assertTrue(rsi(short, 14).isna().all())
        self.assertEqual(rsi(short, 14).name, "RSI_14")

        macd_df = macd(short)
        self.assertEqual(list(macd_df.columns), ["MACD", "MACD_signal", "MACD_hist"])
        self.assertTrue(macd_df.isna().all().all())

        bb_df = bollinger_bands(short)
        self.assertEqual(list(bb_df.columns), ["BB_lower", "BB_middle", "BB_upper"])
        self.assertTrue(bb_df.isna().all().all())

    def test_rsi_masks_warmup_rows(self):
        close = _price_frame(30)["Close"]
        out = rsi(close, length=14)

        self.assertTrue(out.iloc[:14].isna().all())
        self.assertTrue(out.iloc[14:].notna().all())

    def test_macd_handles_swapped_fast_and_slow_parameters(self):
        close = _price_frame(60)["Close"]
        normal = macd(close, fast=12, slow=26, signal=9)
        swapped = macd(close, fast=26, slow=12, signal=9)

        self.assertEqual(list(swapped.columns), ["MACD", "MACD_signal", "MACD_hist"])
        pd.testing.assert_frame_equal(normal, swapped)

    def test_add_indicators_supports_ema_and_is_idempotent(self):
        df = _price_frame(60)
        once = add_indicators(df, sma_lengths=(20,), ema_lengths=(12, 26))
        twice = add_indicators(once, sma_lengths=(20,), ema_lengths=(12, 26))

        for col in ("SMA_20", "EMA_12", "EMA_26", "RSI_14", "MACD", "MACD_signal", "MACD_hist",
                    "BB_lower", "BB_middle", "BB_upper"):
            self.assertIn(col, once.columns)
        pd.testing.assert_frame_equal(once, twice)

    def test_daily_returns(self):
        s = pd.Series([100.0, 105.0, 105.0])
        ret = daily_returns(s)
        self.assertTrue(pd.isna(ret.iloc[0]))
        self.assertAlmostEqual(ret.iloc[1], 0.05)
        self.assertAlmostEqual(ret.iloc[2], 0.0)

    def test_returns_correlation_preserves_mondays_for_5d_vs_7d_calendars(self):
        idx_7d = pd.date_range("2026-01-01", periods=35, freq="D", tz="UTC")
        idx_5d = idx_7d[idx_7d.dayofweek < 5]

        # Construct perfectly proportional cumulative price paths on all calendar days
        base_prices = pd.Series(100.0 * (1.01 ** np.arange(len(idx_7d))), index=idx_7d)
        btc = pd.DataFrame({"Close": base_prices * 500.0}, index=idx_7d)
        aapl = pd.DataFrame({"Close": base_prices.loc[idx_5d]}, index=idx_5d)

        corr = returns_correlation({"AAPL": aapl, "BTC-USD": btc})

        self.assertAlmostEqual(corr.loc["AAPL", "BTC-USD"], 1.0, places=6)
        self.assertAlmostEqual(corr.loc["BTC-USD", "AAPL"], 1.0, places=6)

    def test_returns_correlation_deduplicates_same_day_timestamps_and_respects_min_periods(self):
        idx_dup = pd.DatetimeIndex([
            "2026-01-02 00:00:00-05:00",
            "2026-01-05 00:00:00-05:00",
            "2026-01-05 15:30:00-05:00",
            "2026-01-06 00:00:00-05:00",
            "2026-01-07 00:00:00-05:00",
            "2026-01-08 00:00:00-05:00",
        ])
        df_a = pd.DataFrame({"Close": [100.0, 101.0, 102.0, 104.0, 103.0, 106.0]}, index=idx_dup)
        idx_b = pd.DatetimeIndex([
            "2026-01-02 00:00:00+00:00",
            "2026-01-05 00:00:00+00:00",
            "2026-01-06 00:00:00+00:00",
            "2026-01-07 00:00:00+00:00",
            "2026-01-08 00:00:00+00:00",
        ])
        df_b = pd.DataFrame({"Close": [200.0, 204.0, 208.0, 206.0, 212.0]}, index=idx_b)
        df_1d = df_b.iloc[:1]

        corr = returns_correlation({"A": df_a, "B": df_b, "SHORT": df_1d})
        self.assertAlmostEqual(corr.loc["A", "B"], 1.0, places=6)
        self.assertTrue(pd.isna(corr.loc["A", "SHORT"]))
        self.assertTrue(pd.isna(corr.loc["SHORT", "SHORT"]))


if __name__ == "__main__":
    unittest.main()
