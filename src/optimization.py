"""Risk/carry-cost frontier for additional cash reserves."""

from __future__ import annotations

from math import ceil
from statistics import fmean
from typing import Any

from .engine import percentile, simulate_scenario
from .models import TreasuryAssumptions


def optimize_buffer(assumptions: TreasuryAssumptions) -> dict[str, Any]:
    """Find the lowest modeled carry-plus-funding-cost reserve on a grid.

    The optimizer uses one stressed Monte Carlo sample set for all reserve
    candidates, making comparisons paired and reproducible.
    """
    stress = simulate_scenario(
        assumptions, stressed=True, seed_offset=0, collect_daily=False, retain_samples=True
    )
    low_watermarks = stress["minimum_cash_samples"]
    horizon_factor = assumptions.horizon_days / 365.0
    candidates: list[dict[str, float]] = []

    for index in range(assumptions.optimization_steps):
        reserve = assumptions.max_additional_buffer * index / (assumptions.optimization_steps - 1)
        gaps = [
            max(0.0, assumptions.minimum_cash_buffer - (low + reserve))
            for low in low_watermarks
        ]
        expected_gap = fmean(gaps)
        tail_count = max(1, ceil(len(gaps) * 0.05))
        tail_gap = fmean(sorted(gaps, reverse=True)[:tail_count])
        carry_cost = reserve * assumptions.annual_opportunity_cost_rate * horizon_factor
        funding_cost = expected_gap * assumptions.annual_funding_cost_rate * horizon_factor
        candidates.append({
            "additional_buffer": round(reserve, 2),
            "expected_shortfall": round(expected_gap, 2),
            "tail_shortfall_95": round(tail_gap, 2),
            "buffer_breach_probability": round(sum(gap > 0 for gap in gaps) / len(gaps), 6),
            "carry_cost": round(carry_cost, 2),
            "expected_funding_cost": round(funding_cost, 2),
            "total_modeled_cost": round(carry_cost + funding_cost, 2),
        })

    best = min(candidates, key=lambda item: (item["total_modeled_cost"], item["additional_buffer"]))
    return {
        "currency": assumptions.currency,
        "objective": "Minimize modeled reserve carry cost plus expected stressed liquidity shortfall funding cost over the selected horizon.",
        "selected": best,
        "frontier": candidates,
        "simulation_count": assumptions.simulations,
        "disclaimer": "Grid-search recommendation is a decision-support estimate; validate funding curves, limits, collateral, and operational constraints before use.",
    }
