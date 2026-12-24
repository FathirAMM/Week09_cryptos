import unittest

import numpy as np

import swing_analysis as sa


class MovingAverageTest(unittest.TestCase):
    def test_trailing_window(self):
        np.testing.assert_allclose(sa.moving_average([1, 2, 3, 4], 2), [1, 1.5, 2.5, 3.5])

    def test_keeps_small_prices(self):
        # The old version rounded to n decimals, so n=1 turned 0.00012 into 0.0.
        self.assertAlmostEqual(sa.moving_average([0.00012, 0.00014], 1)[-1], 0.00014)


class LocalMaximaTest(unittest.TestCase):
    def test_simple_peaks(self):
        self.assertEqual(list(sa.local_maxima([0, 2, 1, 3, 1])), [1, 3])

    def test_plateau_counts_once_in_middle(self):
        self.assertEqual(list(sa.local_maxima([0, 2, 2, 2, 1])), [2])

    def test_edges_are_not_peaks(self):
        self.assertEqual(list(sa.local_maxima([5, 1, 5])), [])


class SwingTest(unittest.TestCase):
    def test_no_swing_low_when_price_near_low(self):
        self.assertIsNone(sa.find_swing_low([100, 99, 98], swing_percent=5))

    def test_swing_low_found(self):
        self.assertEqual(sa.find_swing_low([100, 80, 90, 95], swing_percent=5), (1, 80.0))

    def test_fib_levels(self):
        self.assertEqual(sa.fib_levels(100, 200), [150.0, 161.8, 176.4])

    def test_short_setup_finds_high_before_low(self):
        highs = [100, 110, 130, 120, 105, 95, 92, 98, 101, 103]
        lows = [h - 3 for h in highs]
        closes = [h - 1 for h in highs]
        setup = sa.analyze(highs, lows, closes, smooth=1, swing_percent=5, direction="short")
        self.assertTrue(setup.found)
        self.assertEqual(setup.swing_low, 89)
        self.assertEqual(setup.swing_high, 130)
        self.assertLess(setup.swing_high_idx, setup.swing_low_idx)

    def test_long_setup_finds_high_after_low(self):
        highs = [130, 110, 92, 100, 140, 125, 112, 108, 106, 104]
        lows = [h - 3 for h in highs]
        closes = [h - 1 for h in highs]
        setup = sa.analyze(highs, lows, closes, smooth=1, swing_percent=5, direction="long")
        self.assertTrue(setup.found)
        self.assertEqual(setup.swing_high, 140)
        self.assertGreater(setup.swing_high_idx, setup.swing_low_idx)

    def test_no_crash_without_swing_low(self):
        # The old app crashed with IndexError here.
        setup = sa.analyze([10, 10, 10], [9, 9, 9], [10, 10, 10], 1, 5)
        self.assertFalse(setup.found)
        self.assertEqual(sa.entry_checks(setup, 10, 9), [])


class EntryCheckTest(unittest.TestCase):
    def test_short_entries_between_price_and_latest_high(self):
        setup = sa.Setup("short", last_price=155, swing_low=100, swing_high=200, fibs=[150.0, 161.8, 176.4])
        checks = sa.entry_checks(setup, last_high=170, last_low=150)
        self.assertEqual([ok for _, ok, _ in checks], [False, True, False])

    def test_long_entries_below_price_and_low(self):
        setup = sa.Setup("long", last_price=170, swing_low=100, swing_high=200, fibs=[150.0, 161.8, 176.4])
        checks = sa.entry_checks(setup, last_high=172, last_low=165)
        self.assertEqual([ok for _, ok, _ in checks], [True, True, False])


if __name__ == "__main__":
    unittest.main()
