"""Historical forecast backtesting and interval calibration diagnostics."""

from __future__ import annotations

from math import isfinite, sqrt
from statistics import fmean
from typing import Any, Sequence

from . import __version__
from .engine import percentile
from .models import ModelValidationError, TreasuryAssumptions

MAX_BACKTEST_POINTS = 365


def validate_actual_cash(raw_values: Any, expected_days: int) -> list[float]:
    """Validate a bounded series of realized end-of-day cash balances."""
    if not isinstance(raw_values, list):
        raise ModelValidationError({"actual_cash": "Must be a JSON array of daily closing cash balances."})
    if not 1 <= len(raw_values) <= MAX_BACKTEST_POINTS:
        raise ModelValidationError({"actual_cash": f"Provide between 1 and {MAX_BACKTEST_POINTS} daily observations."})
    if len(raw_values) != expected_days:
        raise ModelValidationError({
            "actual_cash": f"Expected exactly {expected_days} daily observations to match the forecast horizon; received {len(raw_values)}."
        })

    values: list[float] = []
    for index, value in enumerate(raw_values, start=1):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ModelValidationError({f"actual_cash[{index - 1}]": "Must be a number."})
        try:
            numeric = float(value)
        except (OverflowError, ValueError):
            raise ModelValidationError({f"actual_cash[{index - 1}]": "Must be finite and within supported limits."}) from None
        if not isfinite(numeric):
            raise ModelValidationError({f"actual_cash[{index - 1}]": "Must be finite."})
        if abs(numeric) > TreasuryAssumptions.MONETARY_LIMIT:
            raise ModelValidationError({
                f"actual_cash[{index - 1}]": f"Absolute value must not exceed {TreasuryAssumptions.MONETARY_LIMIT:g}."
            })
        values.append(numeric)
    return values


def validate_forecast_points(raw_points: Any, expected_days: int) -> list[dict[str, float]]:
    """Validate archived daily forecast percentiles supplied with actuals."""
    if not isinstance(raw_points, list):
        raise ModelValidationError({"forecast_points": "Must be a JSON array of archived forecast percentile rows."})
    if len(raw_points) != expected_days:
        raise ModelValidationError({
            "forecast_points": f"Expected exactly {expected_days} forecast rows; received {len(raw_points)}."
        })
    validated: list[dict[str, float]] = []
    for index, row in enumerate(raw_points, start=1):
        if not isinstance(row, dict):
            raise ModelValidationError({f"forecast_points[{index - 1}]": "Each forecast row must be a JSON object."})
        day_value = row.get("day")
        if isinstance(day_value, bool) or not isinstance(day_value, int) or day_value != index:
            raise ModelValidationError({f"forecast_points[{index - 1}].day": f"Expected sequential integer day {index}."})
        values: dict[str, float] = {}
        for field in ("p05", "median", "p95"):
            value = row.get(field)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ModelValidationError({f"forecast_points[{index - 1}].{field}": "Must be a number."})
            try:
                numeric = float(value)
            except (OverflowError, ValueError):
                raise ModelValidationError({f"forecast_points[{index - 1}].{field}": "Must be finite and within supported limits."}) from None
            if not isfinite(numeric) or abs(numeric) > TreasuryAssumptions.MONETARY_LIMIT:
                raise ModelValidationError({f"forecast_points[{index - 1}].{field}": "Must be finite and within supported monetary limits."})
            values[field] = numeric
        if not values["p05"] <= values["median"] <= values["p95"]:
            raise ModelValidationError({f"forecast_points[{index - 1}]": "Forecast percentiles must satisfy p05 ≤ median ≤ p95."})
        validated.append(values)
    return validated


def _pinball_loss(actual: Sequence[float], predicted: Sequence[float], quantile: float) -> float:
    losses = []
    for observation, estimate in zip(actual, predicted):
        error = observation - estimate
        losses.append(max(quantile * error, (quantile - 1.0) * error))
    return fmean(losses)


def run_backtest(
    actual_cash: Sequence[float],
    forecast_points: Sequence[dict[str, Any]],
    currency: str,
    *,
    forecast_source: str = "uploaded_historical_forecast",
) -> dict[str, Any]:
    """Compare realized balances with daily forecast median and 90% interval."""
    if len(actual_cash) != len(forecast_points):
        raise ValueError("Actual cash series and forecast horizon must have the same length.")
    if not actual_cash:
        raise ValueError("At least one actual observation is required.")

    errors: list[float] = []
    absolute_errors: list[float] = []
    percentage_errors: list[float] = []
    symmetric_percentage_errors: list[float] = []
    lower_predictions: list[float] = []
    median_predictions: list[float] = []
    upper_predictions: list[float] = []
    lower_exceptions = 0
    upper_exceptions = 0
    covered = 0
    daily_results: list[dict[str, Any]] = []

    for day, (actual, forecast) in enumerate(zip(actual_cash, forecast_points), start=1):
        lower = float(forecast["p05"])
        median = float(forecast["median"])
        upper = float(forecast["p95"])
        if not lower <= median <= upper:
            raise ValueError(f"Forecast percentile order is invalid on day {day}.")
        error = median - actual
        absolute_error = abs(error)
        within_interval = lower <= actual <= upper
        exception = "lower" if actual < lower else "upper" if actual > upper else None
        lower_exceptions += exception == "lower"
        upper_exceptions += exception == "upper"
        covered += within_interval
        errors.append(error)
        absolute_errors.append(absolute_error)
        lower_predictions.append(lower)
        median_predictions.append(median)
        upper_predictions.append(upper)
        if abs(actual) > 1e-9:
            percentage_errors.append(absolute_error / abs(actual) * 100.0)
        denominator = abs(actual) + abs(median)
        if denominator > 1e-9:
            symmetric_percentage_errors.append(2.0 * absolute_error / denominator * 100.0)
        daily_results.append({
            "day": day,
            "actual_cash": round(actual, 2),
            "forecast_p05": round(lower, 2),
            "forecast_median": round(median, 2),
            "forecast_p95": round(upper, 2),
            "error_forecast_minus_actual": round(error, 2),
            "absolute_error": round(absolute_error, 2),
            "within_90_percent_interval": within_interval,
            "exception_direction": exception,
        })

    sample_size = len(actual_cash)
    interval_coverage = covered / sample_size
    mae = fmean(absolute_errors)
    rmse = sqrt(fmean([error * error for error in errors]))
    if sample_size < 30:
        status = "insufficient_sample"
    elif 0.85 <= interval_coverage <= 0.95:
        status = "within_calibration_band"
    else:
        status = "coverage_review"

    return {
        "model_version": __version__,
        "currency": currency,
        "forecast_source": forecast_source,
        "sample_size": sample_size,
        "status": status,
        "status_label": {
            "insufficient_sample": "INSUFFICIENT SAMPLE",
            "within_calibration_band": "WITHIN COVERAGE BAND",
            "coverage_review": "COVERAGE REVIEW",
        }[status],
        "metrics": {
            "mae": round(mae, 2),
            "rmse": round(rmse, 2),
            "mean_error_forecast_minus_actual": round(fmean(errors), 2),
            "mape_percent": round(fmean(percentage_errors), 3) if percentage_errors else None,
            "mape_observation_count": len(percentage_errors),
            "smape_percent": round(fmean(symmetric_percentage_errors), 3) if symmetric_percentage_errors else None,
            "p95_absolute_error": round(percentile(absolute_errors, 0.95), 2),
            "interval_90_coverage": round(interval_coverage, 6),
            "expected_interval_coverage": 0.90,
            "coverage_gap_percentage_points": round((interval_coverage - 0.90) * 100.0, 3),
            "lower_exception_count": lower_exceptions,
            "upper_exception_count": upper_exceptions,
            "lower_exception_rate": round(lower_exceptions / sample_size, 6),
            "upper_exception_rate": round(upper_exceptions / sample_size, 6),
            "pinball_loss_p05": round(_pinball_loss(actual_cash, lower_predictions, 0.05), 2),
            "pinball_loss_p50": round(_pinball_loss(actual_cash, median_predictions, 0.50), 2),
            "pinball_loss_p95": round(_pinball_loss(actual_cash, upper_predictions, 0.95), 2),
        },
        "daily_results": daily_results,
        "interpretation": (
            "Fewer than 30 daily observations are available; treat all accuracy and coverage metrics as descriptive only."
            if status == "insufficient_sample" else
            "Empirical 90% interval coverage is outside the simple 85%-95% review band; investigate calibration, regime changes and data alignment."
            if status == "coverage_review" else
            (
                "Empirical interval coverage is inside the simple review band. Confirm that the uploaded archived forecast and actual series share the same dates, currency, and reporting perimeter."
                if forecast_source == "uploaded_historical_forecast" else
                "Empirical interval coverage is inside the simple review band. The comparator is a freshly generated seeded forecast, not an archived point-in-time forecast; this is a calibration diagnostic, not a true out-of-sample backtest."
            )
        ),
        "disclaimer": "Backtesting compares one realized history with one forecast distribution. It is not independent model validation, a guarantee of future accuracy, or a regulatory backtesting result.",
    }
