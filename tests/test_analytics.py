"""Advanced scenario, control-monitoring and reverse-stress tests."""

import unittest
from dataclasses import replace

from src.analytics import _policy_controls, _reverse_stress, run_advanced_analytics
from src.engine import simulate_scenario
from src.models import TreasuryAssumptions


class AdvancedAnalyticsTests(unittest.TestCase):
    def test_scenario_library_has_four_named_cases(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 6,
            "simulations": 100,
        })
        base = simulate_scenario(assumptions)
        stress = simulate_scenario(assumptions, stressed=True)
        result = run_advanced_analytics(assumptions, base, stress)
        self.assertEqual(
            [scenario["id"] for scenario in result["scenarios"]],
            ["policy_stress", "severe_liquidity", "inflow_disruption", "outflow_spike"],
        )

    def test_scenario_risk_is_bounded(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 6,
            "simulations": 100,
        })
        base = simulate_scenario(assumptions)
        stress = simulate_scenario(assumptions, stressed=True)
        result = run_advanced_analytics(assumptions, base, stress)
        for scenario in result["scenarios"]:
            self.assertGreaterEqual(scenario["buffer_breach_probability"], 0.0)
            self.assertLessEqual(scenario["buffer_breach_probability"], 1.0)
            self.assertGreaterEqual(scenario["insolvency_probability"], 0.0)
            self.assertLessEqual(scenario["insolvency_probability"], 1.0)

    def test_policy_monitor_counts_passes_and_breaches(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "opening_cash": 100_000,
            "minimum_cash_buffer": 95_000,
            "daily_inflow": 10_000,
            "daily_outflow": 20_000,
            "horizon_days": 8,
            "simulations": 100,
            "minimum_survival_days": 4,
        })
        severe = simulate_scenario(
            assumptions,
            inflow_haircut=0.6,
            outflow_multiplier=1.8,
            collect_daily=False,
            retain_samples=False,
        )
        controls = _policy_controls(assumptions, severe)
        self.assertEqual(controls["status"], "action_required")
        self.assertEqual(controls["checks_total"], 3)
        self.assertLess(controls["checks_passed"], 3)


    def test_survival_policy_is_not_falsely_passed_beyond_forecast_horizon(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 5,
            "simulations": 100,
            "minimum_survival_days": 30,
        })
        severe = simulate_scenario(assumptions, collect_daily=False, retain_samples=False)
        controls = _policy_controls(assumptions, severe)
        survival_check = next(check for check in controls["checks"] if check["id"] == "survival_probability")
        self.assertFalse(survival_check["assessable"])
        self.assertFalse(survival_check["passed"])
        self.assertIsNone(survival_check["observed"])
        self.assertIn("increase it", survival_check["reason"])

    def test_reverse_stress_finds_threshold_or_reports_censoring(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 8,
            "simulations": 100,
            "opening_cash": 2_000_000,
            "minimum_cash_buffer": 1_900_000,
            "daily_inflow": 100_000,
            "daily_outflow": 110_000,
        })
        result = _reverse_stress(assumptions)
        self.assertIn(result["status"], {"already_breached", "threshold_found", "not_reached"})
        self.assertGreaterEqual(result["buffer_breach_probability"], 0.0)
        self.assertLessEqual(result["buffer_breach_probability"], 1.0)
        self.assertEqual(result["target_probability"], assumptions.max_buffer_breach_probability)


    def test_reverse_stress_returns_zero_when_base_case_is_exactly_at_limit(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 5,
            "simulations": 100,
        })
        base_probability = simulate_scenario(assumptions)["public"]["buffer_breach_probability"]
        exact_limit = replace(assumptions, max_buffer_breach_probability=base_probability)
        result = _reverse_stress(exact_limit)
        self.assertEqual(result["status"], "threshold_found")
        self.assertEqual(result["severity_multiplier"], 0.0)
        self.assertEqual(result["buffer_breach_probability"], base_probability)


    def test_reverse_stress_cash_paths_are_monotonic_in_severity(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 8,
            "simulations": 100,
        })
        lower = simulate_scenario(
            assumptions,
            inflow_haircut=0.10,
            outflow_multiplier=1.10,
            collect_daily=False,
            retain_samples=True,
        )["minimum_cash_samples"]
        higher = simulate_scenario(
            assumptions,
            inflow_haircut=0.50,
            outflow_multiplier=1.50,
            collect_daily=False,
            retain_samples=True,
        )["minimum_cash_samples"]
        self.assertTrue(all(high <= low for low, high in zip(lower, higher)))

    def test_reverse_stress_is_reproducible(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({
            "horizon_days": 5,
            "simulations": 100,
        })
        self.assertEqual(_reverse_stress(assumptions), _reverse_stress(assumptions))


if __name__ == "__main__":
    unittest.main()
