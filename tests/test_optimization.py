"""Reserve optimization tests."""

import unittest

from src.models import TreasuryAssumptions
from src.optimization import optimize_buffer


class OptimizationTests(unittest.TestCase):
    def test_frontier_contains_configured_number_of_candidates(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 8,
            "simulations": 120,
            "optimization_steps": 12,
        })
        result = optimize_buffer(assumptions)
        self.assertEqual(len(result["frontier"]), 12)
        self.assertIn(result["selected"], result["frontier"])

    def test_selected_candidate_has_minimum_modeled_cost(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 8,
            "simulations": 120,
            "optimization_steps": 10,
        })
        result = optimize_buffer(assumptions)
        minimum = min(item["total_modeled_cost"] for item in result["frontier"])
        self.assertEqual(result["selected"]["total_modeled_cost"], minimum)

    def test_frontier_is_reproducible(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 8,
            "simulations": 120,
            "optimization_steps": 10,
        })
        self.assertEqual(optimize_buffer(assumptions), optimize_buffer(assumptions))

    def test_risk_shortfall_does_not_increase_with_more_reserve(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 8,
            "simulations": 120,
            "optimization_steps": 12,
        })
        frontier = optimize_buffer(assumptions)["frontier"]
        breach = [point["buffer_breach_probability"] for point in frontier]
        shortfall = [point["expected_shortfall"] for point in frontier]
        self.assertTrue(all(left >= right for left, right in zip(breach, breach[1:])))
        self.assertTrue(all(left >= right for left, right in zip(shortfall, shortfall[1:])))


if __name__ == "__main__":
    unittest.main()
