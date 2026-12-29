"""Input validation tests."""

import math
import unittest

from src.models import ModelValidationError, TreasuryAssumptions


class TreasuryAssumptionsTests(unittest.TestCase):
    def test_defaults_are_valid_and_currency_neutral(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({})
        self.assertEqual(assumptions.currency, "INR")
        self.assertEqual(assumptions.horizon_days, 90)


    def test_policy_limits_are_validated(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "max_buffer_breach_probability": 0.02,
            "max_insolvency_probability": 0.001,
            "minimum_survival_days": 45,
            "minimum_survival_probability": 0.98,
        })
        self.assertEqual(assumptions.minimum_survival_days, 45)
        with self.assertRaises(ModelValidationError):
            TreasuryAssumptions.from_mapping({"max_buffer_breach_probability": 1.1})
        with self.assertRaises(ModelValidationError):
            TreasuryAssumptions.from_mapping({"minimum_survival_days": 366})
        with self.assertRaises(ModelValidationError):
            TreasuryAssumptions.from_mapping({"minimum_survival_probability": -0.1})

    def test_unknown_fields_are_rejected(self) -> None:
        with self.assertRaises(ModelValidationError) as raised:
            TreasuryAssumptions.from_mapping({"admin": True})
        self.assertIn("Unknown field", raised.exception.errors["payload"])

    def test_non_finite_values_are_rejected(self) -> None:
        with self.assertRaises(ModelValidationError) as raised:
            TreasuryAssumptions.from_mapping({"daily_inflow": math.inf})
        self.assertIn("finite", raised.exception.errors["daily_inflow"])

    def test_boolean_is_not_accepted_as_a_number(self) -> None:
        with self.assertRaises(ModelValidationError) as raised:
            TreasuryAssumptions.from_mapping({"opening_cash": True})
        self.assertIn("number", raised.exception.errors["opening_cash"])

    def test_simulation_limits_are_enforced(self) -> None:
        with self.assertRaises(ModelValidationError):
            TreasuryAssumptions.from_mapping({"simulations": 99})
        with self.assertRaises(ModelValidationError):
            TreasuryAssumptions.from_mapping({"horizon_days": 366})

    def test_minimum_cash_buffer_may_exceed_opening_cash(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "opening_cash": 1_000_000,
            "minimum_cash_buffer": 2_000_000,
        })
        self.assertGreater(assumptions.minimum_cash_buffer, assumptions.opening_cash)


if __name__ == "__main__":
    unittest.main()
