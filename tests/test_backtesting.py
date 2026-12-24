"""Historical forecast backtesting validation and metric tests."""

import math
import unittest

from src.backtesting import run_backtest, validate_actual_cash, validate_forecast_points
from src.models import ModelValidationError


class ActualCashValidationTests(unittest.TestCase):
    def test_accepts_finite_numeric_observations(self) -> None:
        self.assertEqual(validate_actual_cash([10, 12.5, -2], 3), [10.0, 12.5, -2.0])

    def test_requires_an_array(self) -> None:
        with self.assertRaises(ModelValidationError):
            validate_actual_cash("1,2,3", 3)

    def test_requires_exact_forecast_horizon(self) -> None:
        with self.assertRaises(ModelValidationError) as raised:
            validate_actual_cash([1, 2], 3)
        self.assertIn("Expected exactly 3", raised.exception.errors["actual_cash"])

    def test_rejects_booleans_and_non_numeric_values(self) -> None:
        for value in (True, None, "10"):
            with self.subTest(value=value), self.assertRaises(ModelValidationError):
                validate_actual_cash([value], 1)

    def test_rejects_non_finite_values(self) -> None:
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value), self.assertRaises(ModelValidationError):
                validate_actual_cash([value], 1)

    def test_rejects_excessive_monetary_values(self) -> None:
        with self.assertRaises(ModelValidationError):
            validate_actual_cash([1_000_000_000_001], 1)

    def test_enforces_maximum_observation_count(self) -> None:
        with self.assertRaises(ModelValidationError):
            validate_actual_cash([1] * 366, 366)


class ArchivedForecastValidationTests(unittest.TestCase):
    def test_accepts_sequential_valid_forecast_percentiles(self) -> None:
        rows = [
            {"day": 1, "p05": 90, "median": 100, "p95": 110},
            {"day": 2, "p05": 91, "median": 101, "p95": 111},
        ]
        result = validate_forecast_points(rows, 2)
        self.assertEqual(result[0]["median"], 100.0)

    def test_rejects_wrong_day_order(self) -> None:
        with self.assertRaises(ModelValidationError):
            validate_forecast_points([{"day": 2, "p05": 1, "median": 2, "p95": 3}], 1)

    def test_rejects_invalid_percentile_order(self) -> None:
        with self.assertRaises(ModelValidationError):
            validate_forecast_points([{"day": 1, "p05": 2, "median": 1, "p95": 3}], 1)

    def test_rejects_non_finite_forecast_values(self) -> None:
        with self.assertRaises(ModelValidationError):
            validate_forecast_points([{"day": 1, "p05": 1, "median": math.nan, "p95": 3}], 1)


class BacktestingMetricTests(unittest.TestCase):
    def setUp(self) -> None:
        self.forecast = [
            {"p05": 90.0, "median": 100.0, "p95": 110.0},
            {"p05": 91.0, "median": 101.0, "p95": 111.0},
            {"p05": 92.0, "median": 102.0, "p95": 112.0},
            {"p05": 93.0, "median": 103.0, "p95": 113.0},
        ]

    def test_computes_absolute_error_bias_and_interval_coverage(self) -> None:
        result = run_backtest([100, 100, 120, 80], self.forecast, "INR")
        self.assertEqual(result["sample_size"], 4)
        self.assertEqual(result["metrics"]["mae"], 10.5)
        self.assertEqual(result["metrics"]["mean_error_forecast_minus_actual"], 1.5)
        self.assertEqual(result["metrics"]["interval_90_coverage"], 0.5)
        self.assertEqual(result["metrics"]["lower_exception_count"], 1)
        self.assertEqual(result["metrics"]["upper_exception_count"], 1)

    def test_reports_insufficient_sample_for_short_history(self) -> None:
        result = run_backtest([100] * 4, self.forecast, "INR")
        self.assertEqual(result["status"], "insufficient_sample")

    def test_reports_coverage_review_when_interval_coverage_is_low(self) -> None:
        forecast = [{"p05": 90, "median": 100, "p95": 110}] * 30
        result = run_backtest([1000] * 30, forecast, "USD")
        self.assertEqual(result["status"], "coverage_review")
        self.assertEqual(result["metrics"]["upper_exception_count"], 30)

    def test_reports_calibration_band_when_coverage_is_between_thresholds(self) -> None:
        forecast = [{"p05": 90, "median": 100, "p95": 110}] * 30
        actual = [100] * 27 + [80, 120, 100]
        result = run_backtest(actual, forecast, "INR")
        self.assertEqual(result["status"], "within_calibration_band")

    def test_mape_is_omitted_for_zero_actuals_without_division_error(self) -> None:
        forecast = [{"p05": -1, "median": 0, "p95": 1}]
        result = run_backtest([0], forecast, "INR")
        self.assertIsNone(result["metrics"]["mape_percent"])
        self.assertEqual(result["metrics"]["mape_observation_count"], 0)

    def test_rejects_mismatched_forecast_and_actual_lengths(self) -> None:
        with self.assertRaises(ValueError):
            run_backtest([1, 2], self.forecast, "INR")

    def test_rejects_invalid_percentile_order(self) -> None:
        with self.assertRaises(ValueError):
            run_backtest([1], [{"p05": 2, "median": 1, "p95": 3}], "INR")

    def test_daily_result_marks_lower_and_upper_exceptions(self) -> None:
        result = run_backtest([80, 120, 100, 100], self.forecast, "INR")
        self.assertEqual(result["daily_results"][0]["exception_direction"], "lower")
        self.assertEqual(result["daily_results"][1]["exception_direction"], "upper")
        self.assertIsNone(result["daily_results"][2]["exception_direction"])


if __name__ == "__main__":
    unittest.main()
