import unittest

from forecast import forecast_next


class ForecastTests(unittest.TestCase):
    def test_empty_list_gives_zero(self):
        self.assertEqual(forecast_next([]), 0.0)

    def test_single_value_is_repeated(self):
        self.assertEqual(forecast_next([500]), 500.0)

    def test_rising_trend(self):
        self.assertEqual(forecast_next([100, 200, 300]), 400.0)

    def test_flat_trend(self):
        self.assertEqual(forecast_next([250, 250, 250]), 250.0)

    def test_never_negative(self):
        self.assertEqual(forecast_next([300, 200, 100]), 0.0)


if __name__ == "__main__":
    unittest.main()
