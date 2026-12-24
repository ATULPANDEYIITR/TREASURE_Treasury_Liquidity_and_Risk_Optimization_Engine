"""Validated input models for the TREASURE simulation engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
import math
from typing import Any, Mapping


class ModelValidationError(ValueError):
    """Raised when an input payload is incomplete or outside model limits."""

    def __init__(self, errors: Mapping[str, str]):
        self.errors = dict(errors)
        super().__init__("; ".join(f"{key}: {value}" for key, value in self.errors.items()))


@dataclass(frozen=True, slots=True)
class TreasuryAssumptions:
    """Currency-neutral assumptions; every monetary input uses one currency."""

    opening_cash: float = 45_000_000.0
    minimum_cash_buffer: float = 25_000_000.0
    daily_inflow: float = 980_000.0
    daily_outflow: float = 1_000_000.0
    inflow_volatility: float = 0.18
    outflow_volatility: float = 0.15
    horizon_days: int = 90
    simulations: int = 1_800
    stress_inflow_haircut: float = 0.25
    stress_outflow_multiplier: float = 1.15
    annual_opportunity_cost_rate: float = 0.025
    annual_funding_cost_rate: float = 0.12
    max_additional_buffer: float = 30_000_000.0
    optimization_steps: int = 31
    max_buffer_breach_probability: float = 0.05
    max_insolvency_probability: float = 0.005
    minimum_survival_days: int = 30
    minimum_survival_probability: float = 0.95
    seed: int = 42
    currency: str = "INR"

    CURRENCIES = frozenset({"INR", "USD", "EUR", "GBP", "AED", "SGD"})
    MONETARY_LIMIT = 1_000_000_000_000.0

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any] | None) -> "TreasuryAssumptions":
        """Build a model from JSON-like data and reject unknown or unsafe values."""
        if payload is None:
            payload = {}
        if not isinstance(payload, Mapping):
            raise ModelValidationError({"payload": "Expected a JSON object."})

        known = {item.name for item in fields(cls)}
        unknown = sorted(set(payload) - known)
        if unknown:
            raise ModelValidationError({"payload": f"Unknown field(s): {', '.join(unknown)}."})

        defaults = cls()
        values = {name: getattr(defaults, name) for name in known}
        values.update(payload)
        errors: dict[str, str] = {}

        numeric_fields = (
            "opening_cash", "minimum_cash_buffer", "daily_inflow", "daily_outflow",
            "inflow_volatility", "outflow_volatility", "stress_inflow_haircut",
            "stress_outflow_multiplier", "annual_opportunity_cost_rate",
            "annual_funding_cost_rate", "max_additional_buffer",
            "max_buffer_breach_probability", "max_insolvency_probability",
            "minimum_survival_probability",
        )
        for name in numeric_fields:
            value = values[name]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors[name] = "Must be a number."
                continue
            try:
                converted = float(value)
            except (OverflowError, ValueError):
                errors[name] = "Must be a finite number within supported limits."
                continue
            if not math.isfinite(converted):
                errors[name] = "Must be finite."
                continue
            values[name] = converted

        integer_fields = ("horizon_days", "simulations", "optimization_steps", "minimum_survival_days", "seed")
        for name in integer_fields:
            value = values[name]
            if isinstance(value, bool) or not isinstance(value, int):
                errors[name] = "Must be an integer."

        if not isinstance(values["currency"], str) or values["currency"] not in cls.CURRENCIES:
            errors["currency"] = f"Choose one of: {', '.join(sorted(cls.CURRENCIES))}."

        ranges = {
            "opening_cash": (0.01, cls.MONETARY_LIMIT),
            "minimum_cash_buffer": (0.0, cls.MONETARY_LIMIT),
            "daily_inflow": (0.01, cls.MONETARY_LIMIT),
            "daily_outflow": (0.01, cls.MONETARY_LIMIT),
            "inflow_volatility": (0.0, 1.5),
            "outflow_volatility": (0.0, 1.5),
            "stress_inflow_haircut": (0.0, 1.0),
            "stress_outflow_multiplier": (1.0, 5.0),
            "annual_opportunity_cost_rate": (0.0, 1.0),
            "annual_funding_cost_rate": (0.0, 2.0),
            "max_additional_buffer": (0.01, cls.MONETARY_LIMIT),
            "max_buffer_breach_probability": (0.0, 1.0),
            "max_insolvency_probability": (0.0, 1.0),
            "minimum_survival_probability": (0.0, 1.0),
        }
        for name, (minimum, maximum) in ranges.items():
            if name not in errors and not minimum <= values[name] <= maximum:
                errors[name] = f"Must be between {minimum:g} and {maximum:g}."

        integer_ranges = {
            "horizon_days": (1, 365),
            "simulations": (100, 10_000),
            "optimization_steps": (10, 80),
            "minimum_survival_days": (1, 365),
            "seed": (0, 2**32 - 1),
        }
        for name, (minimum, maximum) in integer_ranges.items():
            if name not in errors and not minimum <= values[name] <= maximum:
                errors[name] = f"Must be between {minimum} and {maximum}."

        if errors:
            raise ModelValidationError(errors)
        return cls(**values)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
