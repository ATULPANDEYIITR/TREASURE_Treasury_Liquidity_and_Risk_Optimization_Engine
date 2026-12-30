"""Monte Carlo liquidity forecasting and survival analysis."""

from __future__ import annotations

from math import ceil, exp, log, log1p, sqrt
import random
from array import array
from collections.abc import Sequence
from statistics import fmean
from typing import Any

from .models import TreasuryAssumptions


SYSTEMIC_INFLOW_LOADING = -0.25
SYSTEMIC_OUTFLOW_LOADING = 0.35
LIQUIDITY_BUCKET_DAYS = (1, 7, 14, 30, 60, 90, 180, 365)


def percentile(values: Sequence[float], probability: float) -> float:
    """Linearly interpolated percentile; input is copied before sorting."""
    if not values:
        return 0.0
    if not 0.0 <= probability <= 1.0:
        raise ValueError("probability must be between 0 and 1")
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def _lognormal_parameters(mean: float, coefficient_of_variation: float) -> tuple[float, float]:
    """Return log-space parameters for a lognormal with the requested mean/CV."""
    sigma_squared = log1p(coefficient_of_variation**2)
    return log(mean) - sigma_squared / 2.0, sqrt(sigma_squared)


def simulate_scenario(
    assumptions: TreasuryAssumptions,
    *,
    stressed: bool = False,
    seed_offset: int = 0,
    scenario_name: str | None = None,
    inflow_haircut: float | None = None,
    outflow_multiplier: float | None = None,
    inflow_volatility_multiplier: float = 1.0,
    outflow_volatility_multiplier: float = 1.0,
    collect_daily: bool = True,
    retain_samples: bool = True,
) -> dict[str, Any]:
    """Simulate daily cash paths and return risk metrics plus optional samples.

    The same seed and daily random sequence allow common-random-number
    comparisons between the base, policy and what-if stress cases.
    """
    if inflow_haircut is None:
        inflow_haircut = assumptions.stress_inflow_haircut if stressed else 0.0
    if outflow_multiplier is None:
        outflow_multiplier = assumptions.stress_outflow_multiplier if stressed else 1.0
    if not 0.0 <= inflow_haircut <= 1.0:
        raise ValueError("inflow_haircut must be between 0 and 1")
    if not 1.0 <= outflow_multiplier <= 5.0:
        raise ValueError("outflow_multiplier must be between 1 and 5")
    if not 0.1 <= inflow_volatility_multiplier <= 2.5:
        raise ValueError("inflow_volatility_multiplier must be between 0.1 and 2.5")
    if not 0.1 <= outflow_volatility_multiplier <= 2.5:
        raise ValueError("outflow_volatility_multiplier must be between 0.1 and 2.5")

    rng = random.Random((assumptions.seed + seed_offset) % (2**32))
    effective_inflow_cv = assumptions.inflow_volatility * inflow_volatility_multiplier
    effective_outflow_cv = assumptions.outflow_volatility * outflow_volatility_multiplier
    inflow_mu, inflow_sigma = _lognormal_parameters(assumptions.daily_inflow, effective_inflow_cv)
    outflow_mu, outflow_sigma = _lognormal_parameters(assumptions.daily_outflow, effective_outflow_cv)
    inflow_scale = 1.0 - inflow_haircut

    daily_samples = [array("d") for _ in range(assumptions.horizon_days)] if collect_daily else []
    ending_cash: list[float] = []
    minimum_cash: list[float] = []
    first_buffer_breach_days: list[int] = []
    first_insolvency_days: list[int] = []
    days_below_buffer_samples: list[int] = []
    max_consecutive_breach_samples: list[int] = []
    days_to_recovery_samples: list[int] = []

    idiosyncratic_loading_in = sqrt(1.0 - SYSTEMIC_INFLOW_LOADING**2)
    idiosyncratic_loading_out = sqrt(1.0 - SYSTEMIC_OUTFLOW_LOADING**2)
    censored_day = assumptions.horizon_days + 1

    for _ in range(assumptions.simulations):
        balance = assumptions.opening_cash
        low_watermark = balance
        first_buffer_breach = censored_day
        first_insolvency = censored_day
        path_days_below_buffer = 0
        current_breach_streak = 0
        max_consecutive_breach = 0
        days_to_recovery: int | None = None
        for day in range(1, assumptions.horizon_days + 1):
            systemic_shock = rng.gauss(0.0, 1.0)
            inflow_shock = (
                SYSTEMIC_INFLOW_LOADING * systemic_shock
                + idiosyncratic_loading_in * rng.gauss(0.0, 1.0)
            )
            outflow_shock = (
                SYSTEMIC_OUTFLOW_LOADING * systemic_shock
                + idiosyncratic_loading_out * rng.gauss(0.0, 1.0)
            )
            inflow = inflow_scale * exp(inflow_mu + inflow_sigma * inflow_shock)
            outflow = outflow_multiplier * exp(outflow_mu + outflow_sigma * outflow_shock)
            balance += inflow - outflow
            low_watermark = min(low_watermark, balance)
            if balance < assumptions.minimum_cash_buffer:
                if first_buffer_breach == censored_day:
                    first_buffer_breach = day
                path_days_below_buffer += 1
                current_breach_streak += 1
                max_consecutive_breach = max(max_consecutive_breach, current_breach_streak)
            else:
                current_breach_streak = 0
                if first_buffer_breach != censored_day and days_to_recovery is None:
                    # Recovery is the first later day that closes at or above the policy floor.
                    days_to_recovery = day - first_buffer_breach
            if first_insolvency == censored_day and balance < 0.0:
                first_insolvency = day
            if collect_daily:
                daily_samples[day - 1].append(balance)
        ending_cash.append(balance)
        minimum_cash.append(low_watermark)
        first_buffer_breach_days.append(first_buffer_breach)
        first_insolvency_days.append(first_insolvency)
        days_below_buffer_samples.append(path_days_below_buffer)
        max_consecutive_breach_samples.append(max_consecutive_breach)
        if days_to_recovery is not None:
            days_to_recovery_samples.append(days_to_recovery)

    shortfalls = [max(0.0, assumptions.minimum_cash_buffer - low) for low in minimum_cash]
    tail_count = max(1, ceil(len(shortfalls) * 0.05))
    worst_shortfalls = sorted(shortfalls, reverse=True)[:tail_count]
    breach_count = sum(day <= assumptions.horizon_days for day in first_buffer_breach_days)
    insolvency_count = sum(day <= assumptions.horizon_days for day in first_insolvency_days)
    no_breach_count = assumptions.simulations - breach_count
    breached_indexes = [
        index for index, breach_day in enumerate(first_buffer_breach_days)
        if breach_day <= assumptions.horizon_days
    ]
    breached_days_below = [days_below_buffer_samples[index] for index in breached_indexes]
    breached_max_streaks = [max_consecutive_breach_samples[index] for index in breached_indexes]
    recovery_metrics = {
        "paths_with_buffer_breach": breach_count,
        "paths_recovered_by_horizon": len(days_to_recovery_samples),
        "recovery_probability_given_breach": (
            round(len(days_to_recovery_samples) / breach_count, 6) if breach_count else None
        ),
        "median_days_to_recovery_after_first_breach": (
            round(percentile(days_to_recovery_samples, 0.50), 2) if days_to_recovery_samples else None
        ),
        "p95_days_below_buffer_given_breach": (
            round(percentile(breached_days_below, 0.95), 2) if breached_days_below else None
        ),
        "p95_max_consecutive_breach_days": (
            round(percentile(breached_max_streaks, 0.95), 2) if breached_max_streaks else None
        ),
    }

    daily_percentiles: list[dict[str, float | int]] = []
    liquidity_ladder: list[dict[str, float | int]] = []
    survival_curve: list[dict[str, float | int]] = []
    if collect_daily:
        for day, balances in enumerate(daily_samples, start=1):
            daily_percentiles.append({
                "day": day,
                "p05": round(percentile(balances, 0.05), 2),
                "median": round(percentile(balances, 0.50), 2),
                "p95": round(percentile(balances, 0.95), 2),
            })
        bucket_days = sorted({min(day, assumptions.horizon_days) for day in LIQUIDITY_BUCKET_DAYS})
        for day in bucket_days:
            balances = daily_samples[day - 1]
            breach_probability = sum(breach_day <= day for breach_day in first_buffer_breach_days) / assumptions.simulations
            liquidity_ladder.append({
                "day": day,
                "p05": round(percentile(balances, 0.05), 2),
                "median": round(percentile(balances, 0.50), 2),
                "p95": round(percentile(balances, 0.95), 2),
                "buffer_breach_probability": round(breach_probability, 6),
            })
            survival_curve.append({
                "day": day,
                "survival_probability": round(1.0 - breach_probability, 6),
            })

    survival_p50 = percentile(first_buffer_breach_days, 0.50)
    survival_p95 = percentile(first_buffer_breach_days, 0.95)
    public_result = {
        "scenario": scenario_name or ("stress" if stressed else "base"),
        "ending_cash": {
            "p05": round(percentile(ending_cash, 0.05), 2),
            "median": round(percentile(ending_cash, 0.50), 2),
            "p95": round(percentile(ending_cash, 0.95), 2),
            "mean": round(fmean(ending_cash), 2),
        },
        "minimum_cash": {
            "p05": round(percentile(minimum_cash, 0.05), 2),
            "median": round(percentile(minimum_cash, 0.50), 2),
        },
        "buffer_breach_probability": round(breach_count / assumptions.simulations, 6),
        "insolvency_probability": round(insolvency_count / assumptions.simulations, 6),
        "expected_buffer_shortfall": round(fmean(shortfalls), 2),
        "shortfall_p95": round(percentile(shortfalls, 0.95), 2),
        "conditional_tail_shortfall_95": round(fmean(worst_shortfalls), 2),
        "survival": {
            "median_days_to_buffer_breach": round(survival_p50, 2),
            "p95_days_to_buffer_breach": round(survival_p95, 2),
            "no_breach_by_horizon_probability": round(no_breach_count / assumptions.simulations, 6),
            "right_censored_day": censored_day,
            "recovery": recovery_metrics,
        },
        "daily_percentiles": daily_percentiles,
        "liquidity_ladder": liquidity_ladder,
        "survival_curve": survival_curve,
    }
    return {
        "public": public_result,
        "minimum_cash_samples": minimum_cash if retain_samples else [],
        "first_buffer_breach_days": first_buffer_breach_days,
        "first_insolvency_days": first_insolvency_days,
    }


def run_analysis(assumptions: TreasuryAssumptions) -> dict[str, Any]:
    """Run base, policy stress, scenario library, controls and reverse stress."""
    from .analytics import run_advanced_analytics

    base = simulate_scenario(assumptions, stressed=False, scenario_name="base")
    policy_stress = simulate_scenario(assumptions, stressed=True, scenario_name="policy_stress")
    advanced = run_advanced_analytics(assumptions, base, policy_stress)
    return {
        "model_version": "1.2.0",
        "currency": assumptions.currency,
        "assumptions": assumptions.to_dict(),
        "base": base["public"],
        "stress": policy_stress["public"],
        "scenarios": advanced["scenarios"],
        "risk_controls": advanced["risk_controls"],
        "reverse_stress": advanced["reverse_stress"],
        "methodology": "Monte Carlo daily cash-flow paths with common random numbers, correlated adverse flow shocks, liquidity survival analysis, scenario stress testing and policy controls.",
        "disclaimer": "Illustrative planning model. Not a forecast guarantee, investment recommendation, regulatory liquidity measure, or substitute for verified treasury data and professional controls.",
    }
