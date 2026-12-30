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


    def test_survival_and_liquidity_ladder_are_consistent(self) -> None:
        result = simulate_scenario(self.assumptions)["public"]
        self.assertGreaterEqual(result["survival"]["no_breach_by_horizon_probability"], 0.0)
        self.assertLessEqual(result["survival"]["no_breach_by_horizon_probability"], 1.0)
        self.assertEqual(result["liquidity_ladder"][-1]["day"], self.assumptions.horizon_days)
        for bucket in result["liquidity_ladder"]:
            self.assertLessEqual(bucket["p05"], bucket["median"])
            self.assertLessEqual(bucket["median"], bucket["p95"])
            self.assertGreaterEqual(bucket["buffer_breach_probability"], 0.0)
            self.assertLessEqual(bucket["buffer_breach_probability"], 1.0)

    def test_early_breach_days_are_captured(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "opening_cash": 100_000,
            "minimum_cash_buffer": 99_000,
            "daily_inflow": 10_000,
            "daily_outflow": 20_000,
            "horizon_days": 8,
            "simulations": 100,
        })
        result = simulate_scenario(assumptions)
        self.assertTrue(all(day <= 8 for day in result["first_buffer_breach_days"]))
        self.assertEqual(result["public"]["buffer_breach_probability"], 1.0)

    def test_breach_duration_is_reported_when_paths_never_recover(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "opening_cash": 100_000,
            "minimum_cash_buffer": 99_000,
            "daily_inflow": 10_000,
            "daily_outflow": 20_000,
            "inflow_volatility": 0.0,
            "outflow_volatility": 0.0,
            "horizon_days": 8,
            "simulations": 100,
        })
        recovery = simulate_scenario(assumptions)["public"]["survival"]["recovery"]
        self.assertEqual(recovery["paths_with_buffer_breach"], 100)
        self.assertEqual(recovery["paths_recovered_by_horizon"], 0)
        self.assertEqual(recovery["recovery_probability_given_breach"], 0.0)
        self.assertIsNone(recovery["median_days_to_recovery_after_first_breach"])
        self.assertEqual(recovery["p95_days_below_buffer_given_breach"], 8.0)
        self.assertEqual(recovery["p95_max_consecutive_breach_days"], 8.0)

    def test_recovery_probability_and_duration_are_reported(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "opening_cash": 100.0,
            "minimum_cash_buffer": 100.0,
            "daily_inflow": 100.0,
            "daily_outflow": 100.0,
            "inflow_volatility": 1.5,
            "outflow_volatility": 1.5,
            "horizon_days": 5,
            "simulations": 200,
            "seed": 0,
        })
        recovery = simulate_scenario(assumptions)["public"]["survival"]["recovery"]
        self.assertGreater(recovery["paths_with_buffer_breach"], 0)
        self.assertGreater(recovery["paths_recovered_by_horizon"], 0)
        self.assertGreaterEqual(recovery["recovery_probability_given_breach"], 0.0)
        self.assertLessEqual(recovery["recovery_probability_given_breach"], 1.0)
        self.assertGreaterEqual(recovery["median_days_to_recovery_after_first_breach"], 1.0)
        self.assertLessEqual(recovery["p95_days_below_buffer_given_breach"], 5.0)

    def test_recovery_fields_are_not_applicable_when_no_path_breaches(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "opening_cash": 100.0,
            "minimum_cash_buffer": 0.0,
            "daily_inflow": 100.0,
            "daily_outflow": 1.0,
            "inflow_volatility": 0.0,
            "outflow_volatility": 0.0,
            "horizon_days": 5,
            "simulations": 100,
        })
        recovery = simulate_scenario(assumptions)["public"]["survival"]["recovery"]
        self.assertEqual(recovery["paths_with_buffer_breach"], 0)
        self.assertIsNone(recovery["recovery_probability_given_breach"])
        self.assertIsNone(recovery["p95_days_below_buffer_given_breach"])
        self.assertIsNone(recovery["p95_max_consecutive_breach_days"])

    def test_daily_samples_can_be_skipped_for_risk_probes(self) -> None:
        result = simulate_scenario(self.assumptions, collect_daily=False, retain_samples=False)
        self.assertEqual(result["public"]["daily_percentiles"], [])
        self.assertEqual(result["minimum_cash_samples"], [])
        self.assertEqual(len(result["first_buffer_breach_days"]), self.assumptions.simulations)

    def test_risk_probabilities_are_bounded(self) -> None:
        result = simulate_scenario(self.assumptions)["public"]
        self.assertGreaterEqual(result["buffer_breach_probability"], 0.0)
        self.assertLessEqual(result["buffer_breach_probability"], 1.0)
        self.assertGreaterEqual(result["insolvency_probability"], 0.0)
        self.assertLessEqual(result["insolvency_probability"], 1.0)


if __name__ == "__main__":
    unittest.main()
