"""Monte Carlo liquidity forecasting and risk measurement."""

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


def percentile(values: Sequence[float], probability: float) -> float:
    """Linearly interpolated percentile; input is copied before sorting."""
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def _lognormal_parameters(mean: float, coefficient_of_variation: float) -> tuple[float, float]:
    sigma_squared = log1p(coefficient_of_variation**2)
    return log(mean) - sigma_squared / 2.0, sqrt(sigma_squared)


def simulate_scenario(
    assumptions: TreasuryAssumptions,
    *,
    stressed: bool = False,
    seed_offset: int = 0,
) -> dict[str, Any]:
    """Simulate daily cash paths and return aggregate metrics plus path samples."""
    rng = random.Random((assumptions.seed + seed_offset) % (2**32))
    inflow_mu, inflow_sigma = _lognormal_parameters(
        assumptions.daily_inflow, assumptions.inflow_volatility
    )
    outflow_mu, outflow_sigma = _lognormal_parameters(
        assumptions.daily_outflow, assumptions.outflow_volatility
    )
    inflow_scale = 1.0 - assumptions.stress_inflow_haircut if stressed else 1.0
    outflow_scale = assumptions.stress_outflow_multiplier if stressed else 1.0

    daily_samples = [array("d") for _ in range(assumptions.horizon_days)]
    ending_cash: list[float] = []
    minimum_cash: list[float] = []

    idiosyncratic_loading_in = sqrt(1.0 - SYSTEMIC_INFLOW_LOADING**2)
    idiosyncratic_loading_out = sqrt(1.0 - SYSTEMIC_OUTFLOW_LOADING**2)

    for _ in range(assumptions.simulations):
        balance = assumptions.opening_cash
        low_watermark = balance
        for day in range(assumptions.horizon_days):
            systemic_shock = rng.gauss(0.0, 1.0)
            inflow_shock = (
                SYSTEMIC_INFLOW_LOADING * systemic_shock
                + idiosyncratic_loading_in * rng.gauss(0.0, 1.0)
            )
            outflow_shock = (
                SYSTEMIC_OUTFLOW_LOADING * systemic_shock
                + idiosyncratic_loading_out * rng.gauss(0.0, 1.0)
            )
            inflow = inflow_scale * exp(
                inflow_mu + inflow_sigma * inflow_shock
            )
            outflow = outflow_scale * exp(
                outflow_mu + outflow_sigma * outflow_shock
            )
            balance += inflow - outflow
            low_watermark = min(low_watermark, balance)
            daily_samples[day].append(balance)
        ending_cash.append(balance)
        minimum_cash.append(low_watermark)

    shortfalls = [max(0.0, assumptions.minimum_cash_buffer - low) for low in minimum_cash]
    tail_count = max(1, ceil(len(shortfalls) * 0.05))
    worst_shortfalls = sorted(shortfalls, reverse=True)[:tail_count]
    breach_count = sum(value > 0.0 for value in shortfalls)
    insolvency_count = sum(value < 0.0 for value in minimum_cash)

    daily_percentiles = []
    for day, balances in enumerate(daily_samples, start=1):
        daily_percentiles.append({
            "day": day,
            "p05": round(percentile(balances, 0.05), 2),
            "median": round(percentile(balances, 0.50), 2),
            "p95": round(percentile(balances, 0.95), 2),
        })

    public_result = {
        "scenario": "stress" if stressed else "base",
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
        "daily_percentiles": daily_percentiles,
    }
    return {"public": public_result, "minimum_cash_samples": minimum_cash}


def run_analysis(assumptions: TreasuryAssumptions) -> dict[str, Any]:
    """Run paired base and stressed forecasts using separate reproducible streams."""
    base = simulate_scenario(assumptions, stressed=False)
    stress = simulate_scenario(assumptions, stressed=True, seed_offset=0)
    return {
        "model_version": "1.0.0",
        "currency": assumptions.currency,
        "assumptions": assumptions.to_dict(),
        "base": base["public"],
        "stress": stress["public"],
        "methodology": "Monte Carlo daily cash-flow paths with positively correlated adverse flow shocks.",
        "disclaimer": "Illustrative planning model. Not a forecast guarantee, investment recommendation, or substitute for verified treasury data and professional controls.",
    }
