# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from rsi_strategy import (Candle, bollinger_bands, evaluate_signals, generate_signals,
                          load_candles, modeled_spread_points, simple_moving_average, wilder_rsi)


def make_candles(closes):
    start = datetime(2024, 1, 1, 9, 15)
    return [Candle(start + timedelta(hours=index), close, close, close, close)
            for index, close in enumerate(closes)]


class RsiMathTests(unittest.TestCase):
    def test_wilder_rsi_hand_calculated(self):
        values = wilder_rsi([10.0, 12.0, 11.0, 13.0], period=2)
        self.assertEqual(values[:2], [None, None])
        self.assertAlmostEqual(values[2], 66.6666667, places=6)
        self.assertAlmostEqual(values[3], 85.7142857, places=6)

    def test_rsi_period_is_honored(self):
        closes = [100.0, 102.0, 101.0, 103.0, 102.0, 104.0]
        self.assertIsNotNone(wilder_rsi(closes, period=2)[2])
        self.assertIsNone(wilder_rsi(closes, period=4)[2])
        self.assertIsNotNone(wilder_rsi(closes, period=4)[4])

    def test_rsi_edge_cases(self):
        self.assertEqual(wilder_rsi([1.0, 2.0, 3.0, 4.0], period=2)[-1], 100.0)
        self.assertEqual(wilder_rsi([4.0, 3.0, 2.0, 1.0], period=2)[-1], 0.0)
        self.assertEqual(wilder_rsi([5.0, 5.0, 5.0, 5.0], period=2)[-1], 50.0)
        self.assertEqual(wilder_rsi([5.0, 6.0], period=35), [None, None])

    def test_sma_and_bollinger_use_rsi_series(self):
        values = [10.0, 20.0, 30.0, 40.0]
        self.assertEqual(simple_moving_average(values, 2), [None, 15.0, 25.0, 35.0])
        lower, middle, upper = bollinger_bands(values, period=2, deviations=2.0)
        self.assertEqual(middle[-1], 35.0)
        self.assertAlmostEqual(upper[-1], 45.0)
        self.assertAlmostEqual(lower[-1], 25.0)


class SignalTests(unittest.TestCase):
    def test_overbought_cross_down_and_oversold_cross_up(self):
        candles = make_candles([100.0] * 8)
        rsi = [50.0, 70.0, 68.0, 60.0, 40.0, 30.0, 32.0, 40.0]
        sma = [50.0, 60.0, 62.0, 63.0, 45.0, 38.0, 36.0, 37.0]
        signals = generate_signals(candles, rsi, sma)
        self.assertEqual([signal.kind for signal in signals],
                         ["SELL_CALL_SPREAD", "SELL_PUT_SPREAD"])
        self.assertEqual([signal.index for signal in signals], [3, 7])

    def test_cross_without_extreme_is_not_a_signal(self):
        candles = make_candles([100.0] * 4)
        signals = generate_signals(candles, [50.0, 60.0, 55.0, 45.0], [50.0, 52.0, 53.0, 54.0])
        self.assertEqual(signals, [])


class LoaderTests(unittest.TestCase):
    def write_csv(self, text):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
        handle.write(text)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return handle.name

    def test_loader_accepts_bom_and_header(self):
        path = self.write_csv("\ufeffdatetime,open,high,low,close\n01-01-24 9:15,100,101,99,100.5\n"
                              "01-01-24 10:15,100.5,102,100,101.5\n")
        dataset = load_candles(path)
        self.assertEqual(len(dataset.candles), 2)
        self.assertEqual(dataset.warnings, [])

    def test_loader_rejects_duplicates_and_unsorted(self):
        duplicate = self.write_csv("01-01-24 9:15,100,101,99,100\n01-01-24 9:15,100,101,99,100\n")
        with self.assertRaises(ValueError):
            load_candles(duplicate)
        unsorted = self.write_csv("01-01-24 10:15,100,101,99,100\n01-01-24 9:15,100,101,99,100\n")
        with self.assertRaises(ValueError):
            load_candles(unsorted)

    def test_loader_rejects_bad_prices_and_warns_on_ohlc(self):
        bad = self.write_csv("01-01-24 9:15,100,101,99,-1\n01-01-24 10:15,100,101,99,100\n")
        with self.assertRaises(ValueError):
            load_candles(bad)
        inconsistent = self.write_csv("01-01-24 9:15,100,99,98,100\n01-01-24 10:15,100,101,99,100\n")
        self.assertEqual(len(load_candles(inconsistent).warnings), 1)


class BacktestTests(unittest.TestCase):
    def test_modeled_payoff_is_capped(self):
        self.assertEqual(modeled_spread_points("SELL_CALL_SPREAD", 100.0, 90.0, 10.0, 50.0, 2.0), 8.0)
        self.assertEqual(modeled_spread_points("SELL_CALL_SPREAD", 100.0, 500.0, 10.0, 50.0, 2.0), -42.0)
        self.assertEqual(modeled_spread_points("SELL_PUT_SPREAD", 100.0, 0.0, 10.0, 50.0, 2.0), -42.0)

    def test_no_overlap_and_data_end_rules(self):
        candles = make_candles([100.0 + index for index in range(10)])
        rsi = [50.0, 70.0, 60.0, 70.0, 60.0, 50.0, 50.0, 50.0, 50.0, 50.0]
        sma = [50.0, 60.0, 62.0, 60.0, 62.0, 50.0, 50.0, 50.0, 50.0, 50.0]
        signals = generate_signals(candles, rsi, sma)
        trades, skipped_open, skipped_end = evaluate_signals(candles, signals, horizon=5)
        self.assertEqual(len(signals), 2)
        self.assertEqual(len(trades), 1)
        self.assertEqual(skipped_open, 1)
        self.assertEqual(skipped_end, 0)


if __name__ == "__main__":
    unittest.main()
