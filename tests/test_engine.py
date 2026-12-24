"""Monte Carlo engine tests."""

import random
import unittest

from src.engine import _lognormal_parameters, percentile, simulate_scenario
from src.models import TreasuryAssumptions


class EngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 12,
            "simulations": 150,
            "seed": 99,
        })

    def test_percentile_interpolates_and_handles_empty_input(self) -> None:
        self.assertEqual(percentile([], 0.5), 0.0)
        self.assertEqual(percentile([1.0, 2.0, 3.0], 0.5), 2.0)
        self.assertAlmostEqual(percentile([0.0, 10.0], 0.25), 2.5)

    def test_lognormal_parameters_preserve_arithmetic_mean(self) -> None:
        target_mean = 125.0
        mu, sigma = _lognormal_parameters(target_mean, 0.4)
        rng = random.Random(17)
        sample = [rng.lognormvariate(mu, sigma) for _ in range(20_000)]
        sample_mean = sum(sample) / len(sample)
        self.assertLess(abs(sample_mean - target_mean) / target_mean, 0.02)

    def test_simulation_is_reproducible(self) -> None:
        first = simulate_scenario(self.assumptions)["public"]
        second = simulate_scenario(self.assumptions)["public"]
        self.assertEqual(first["ending_cash"], second["ending_cash"])
        self.assertEqual(first["daily_percentiles"], second["daily_percentiles"])

    def test_daily_percentiles_are_ordered_and_match_horizon(self) -> None:
        result = simulate_scenario(self.assumptions)["public"]
        self.assertEqual(len(result["daily_percentiles"]), self.assumptions.horizon_days)
        for point in result["daily_percentiles"]:
            self.assertLessEqual(point["p05"], point["median"])
            self.assertLessEqual(point["median"], point["p95"])

    def test_stress_case_applies_adverse_flows(self) -> None:
        base = simulate_scenario(self.assumptions, stressed=False)["public"]
        stress = simulate_scenario(self.assumptions, stressed=True)["public"]
        self.assertLess(stress["ending_cash"]["mean"], base["ending_cash"]["mean"])
        self.assertEqual(stress["scenario"], "stress")

    def test_risk_probabilities_are_bounded(self) -> None:
        result = simulate_scenario(self.assumptions)["public"]
        self.assertGreaterEqual(result["buffer_breach_probability"], 0.0)
        self.assertLessEqual(result["buffer_breach_probability"], 1.0)
        self.assertGreaterEqual(result["insolvency_probability"], 0.0)
        self.assertLessEqual(result["insolvency_probability"], 1.0)


if __name__ == "__main__":
    unittest.main()
