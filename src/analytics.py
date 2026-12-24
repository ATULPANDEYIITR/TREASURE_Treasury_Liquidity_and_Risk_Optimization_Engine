"""Scenario library, policy monitoring, and reverse-stress analytics."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from .engine import simulate_scenario
from .models import TreasuryAssumptions


def _scenario_definitions(assumptions: TreasuryAssumptions) -> list[dict[str, Any]]:
    """Return named, transparent scenarios; user-configured policy stress is retained."""
    return [
        {
            "id": "policy_stress",
            "name": "Policy stress",
            "description": "User-configured inflow haircut and outflow multiplier.",
            "inflow_haircut": assumptions.stress_inflow_haircut,
            "outflow_multiplier": assumptions.stress_outflow_multiplier,
            "inflow_volatility_multiplier": 1.0,
            "outflow_volatility_multiplier": 1.0,
        },
        {
            "id": "severe_liquidity",
            "name": "Severe liquidity squeeze",
            "description": "Material collection delay with elevated payment demand and flow volatility.",
            "inflow_haircut": max(0.40, assumptions.stress_inflow_haircut),
            "outflow_multiplier": max(1.30, assumptions.stress_outflow_multiplier),
            "inflow_volatility_multiplier": 1.20,
            "outflow_volatility_multiplier": 1.30,
        },
        {
            "id": "inflow_disruption",
            "name": "Inflow disruption",
            "description": "Severe receipts disruption with a smaller increase in payment outflows.",
            "inflow_haircut": max(0.55, assumptions.stress_inflow_haircut),
            "outflow_multiplier": max(1.10, assumptions.stress_outflow_multiplier),
            "inflow_volatility_multiplier": 1.40,
            "outflow_volatility_multiplier": 1.10,
        },
        {
            "id": "outflow_spike",
            "name": "Outflow spike",
            "description": "Payment acceleration and elevated outflow uncertainty.",
            "inflow_haircut": max(0.15, assumptions.stress_inflow_haircut),
            "outflow_multiplier": max(1.50, assumptions.stress_outflow_multiplier),
            "inflow_volatility_multiplier": 1.10,
            "outflow_volatility_multiplier": 1.50,
        },
    ]


def _public_scenario(
    definition: dict[str, Any], result: dict[str, Any], base_result: dict[str, Any]
) -> dict[str, Any]:
    metrics = result["public"]
    base_metrics = base_result["public"]
    return {
        "id": definition["id"],
        "name": definition["name"],
        "description": definition["description"],
        "inflow_haircut": definition["inflow_haircut"],
        "outflow_multiplier": definition["outflow_multiplier"],
        "inflow_volatility_multiplier": definition["inflow_volatility_multiplier"],
        "outflow_volatility_multiplier": definition["outflow_volatility_multiplier"],
        "ending_cash_p05": metrics["ending_cash"]["p05"],
        "ending_cash_median": metrics["ending_cash"]["median"],
        "buffer_breach_probability": metrics["buffer_breach_probability"],
        "delta_buffer_breach_probability": round(
            metrics["buffer_breach_probability"] - base_metrics["buffer_breach_probability"], 6
        ),
        "delta_ending_cash_p05": round(
            metrics["ending_cash"]["p05"] - base_metrics["ending_cash"]["p05"], 2
        ),
        "insolvency_probability": metrics["insolvency_probability"],
        "expected_buffer_shortfall": metrics["expected_buffer_shortfall"],
        "no_breach_by_horizon_probability": metrics["survival"]["no_breach_by_horizon_probability"],
    }


def _policy_controls(
    assumptions: TreasuryAssumptions,
    severe_result: dict[str, Any],
) -> dict[str, Any]:
    metrics = severe_result["public"]
    first_breach = severe_result["first_buffer_breach_days"]
    target_day = assumptions.minimum_survival_days
    survival_assessable = target_day <= assumptions.horizon_days
    survival_probability = (
        sum(day > target_day for day in first_breach) / assumptions.simulations
        if survival_assessable else None
    )

    checks = [
        {
            "id": "buffer_breach_probability",
            "label": "Maximum buffer breach probability",
            "observed": metrics["buffer_breach_probability"],
            "limit": assumptions.max_buffer_breach_probability,
            "operator": "<=",
            "passed": metrics["buffer_breach_probability"] <= assumptions.max_buffer_breach_probability,
            "unit": "probability",
        },
        {
            "id": "insolvency_probability",
            "label": "Maximum insolvency probability",
            "observed": metrics["insolvency_probability"],
            "limit": assumptions.max_insolvency_probability,
            "operator": "<=",
            "passed": metrics["insolvency_probability"] <= assumptions.max_insolvency_probability,
            "unit": "probability",
        },
        {
            "id": "survival_probability",
            "label": f"Survival probability through day {target_day}",
            "observed": round(survival_probability, 6) if survival_probability is not None else None,
            "limit": assumptions.minimum_survival_probability,
            "operator": ">=",
            "passed": survival_assessable and survival_probability >= assumptions.minimum_survival_probability,
            "assessable": survival_assessable,
            "reason": None if survival_assessable else (
                f"Forecast horizon is {assumptions.horizon_days} days; increase it to assess the {target_day}-day survival requirement."
            ),
            "unit": "probability",
        },
    ]
    failures = sum(not check["passed"] for check in checks)
    if failures == 0:
        status = "within_limits"
    elif failures == 1:
        status = "attention"
    else:
        status = "action_required"
    return {
        "status": status,
        "status_label": {
            "within_limits": "WITHIN LIMITS",
            "attention": "ATTENTION REQUIRED",
            "action_required": "ACTION REQUIRED",
        }[status],
        "evaluation_scenario": "severe_liquidity",
        "target_survival_days_assessed": target_day if survival_assessable else None,
        "forecast_horizon_days": assumptions.horizon_days,
        "checks_passed": len(checks) - failures,
        "checks_total": len(checks),
        "checks": checks,
        "disclaimer": "Policy checks use the modeled severe-liquidity scenario. They are not regulatory or board-approved limits unless formally adopted and validated by the organization.",
    }


def _reverse_stress(assumptions: TreasuryAssumptions) -> dict[str, Any]:
    """Find the smallest stress multiplier that reaches the buffer-breach limit."""
    target = assumptions.max_buffer_breach_probability
    base_haircut = max(assumptions.stress_inflow_haircut, 0.05)
    base_outflow_increment = max(assumptions.stress_outflow_multiplier - 1.0, 0.05)
    cache: dict[float, tuple[float, float, float]] = {}

    def evaluate(severity: float) -> tuple[float, float, float]:
        key = round(severity, 6)
        if key in cache:
            return cache[key]
        haircut = min(1.0, base_haircut * severity)
        multiplier = min(5.0, 1.0 + base_outflow_increment * severity)
        # Keep flow volatility fixed so breach probability is monotonic in
        # severity: higher haircut and higher outflow multiplier can only
        # reduce every path's cash balance under common random numbers.
        result = simulate_scenario(
            assumptions,
            scenario_name="reverse_stress_probe",
            inflow_haircut=haircut,
            outflow_multiplier=multiplier,
            inflow_volatility_multiplier=1.0,
            outflow_volatility_multiplier=1.0,
            collect_daily=False,
            retain_samples=False,
        )
        probability = result["public"]["buffer_breach_probability"]
        cache[key] = (probability, haircut, multiplier)
        return cache[key]

    baseline_probability, _, _ = evaluate(0.0)
    if baseline_probability >= target:
        probability, haircut, multiplier = evaluate(0.0)
        already_above = baseline_probability > target
        return {
            "status": "already_breached" if already_above else "threshold_found",
            "severity_multiplier": 0.0,
            "inflow_haircut": haircut,
            "outflow_multiplier": multiplier,
            "buffer_breach_probability": probability,
            "target_probability": target,
            "iterations": 0,
            "interpretation": (
                "The modeled base case already exceeds the configured buffer-breach limit."
                if already_above else
                "The modeled base case is exactly at the configured buffer-breach limit; no incremental stress is required."
            ),
        }

    low, high = 0.0, 4.0
    high_probability, high_haircut, high_multiplier = evaluate(high)
    if high_probability < target:
        return {
            "status": "not_reached",
            "severity_multiplier": None,
            "inflow_haircut": high_haircut,
            "outflow_multiplier": high_multiplier,
            "buffer_breach_probability": high_probability,
            "target_probability": target,
            "iterations": 0,
            "search_ceiling": high,
            "interpretation": "The configured risk threshold was not reached within the reverse-stress search range.",
        }

    iterations = 9
    for _ in range(iterations):
        midpoint = (low + high) / 2.0
        probability, _, _ = evaluate(midpoint)
        if probability >= target:
            high = midpoint
        else:
            low = midpoint
    probability, haircut, multiplier = evaluate(high)
    return {
        "status": "threshold_found",
        "severity_multiplier": round(high, 4),
        "inflow_haircut": round(haircut, 6),
        "outflow_multiplier": round(multiplier, 6),
        "buffer_breach_probability": probability,
        "target_probability": target,
        "iterations": iterations,
        "search_ceiling": 4.0,
        "interpretation": "Approximate minimum joint stress severity at which the modeled buffer-breach probability reaches the configured limit.",
    }


def run_advanced_analytics(
    assumptions: TreasuryAssumptions,
    base_result: dict[str, Any],
    policy_stress_result: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate named stresses, severe-case policy controls and reverse stress."""
    definitions = _scenario_definitions(assumptions)
    scenarios: list[dict[str, Any]] = []
    severe_result: dict[str, Any] | None = None

    for definition in definitions:
        if definition["id"] == "policy_stress":
            result = policy_stress_result
        else:
            result = simulate_scenario(
                assumptions,
                scenario_name=definition["id"],
                inflow_haircut=definition["inflow_haircut"],
                outflow_multiplier=definition["outflow_multiplier"],
                inflow_volatility_multiplier=definition["inflow_volatility_multiplier"],
                outflow_volatility_multiplier=definition["outflow_volatility_multiplier"],
                collect_daily=False,
                retain_samples=False,
            )
        scenarios.append(_public_scenario(definition, result, base_result))
        if definition["id"] == "severe_liquidity":
            severe_result = result

    if severe_result is None:
        raise RuntimeError("Severe-liquidity scenario was not evaluated.")
    return {
        "scenarios": scenarios,
        "risk_controls": _policy_controls(assumptions, severe_result),
        "reverse_stress": _reverse_stress(assumptions),
    }
