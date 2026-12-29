"""Dashboard experience asset and accessibility contract tests."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


class DashboardExperienceAssetTests(unittest.TestCase):
    def test_progressive_experience_assets_exist_and_are_nonempty(self) -> None:
        for filename in ("experience.css", "experience.js"):
            with self.subTest(filename=filename):
                asset = WEB / filename
                self.assertTrue(asset.is_file())
                self.assertGreater(asset.stat().st_size, 1000)

    def test_dashboard_loads_experience_assets_after_base_assets(self) -> None:
        html = (WEB / "index.html").read_text(encoding="utf-8")
        self.assertLess(html.index("/styles.css"), html.index("/experience.css"))
        self.assertLess(html.index("/app.js"), html.index("/experience.js"))
        self.assertIn('href="#mainContent"', html)
        self.assertIn('aria-label="Dashboard workspace tools"', html)

    def test_command_palette_has_searchable_keyboard_actions(self) -> None:
        html = (WEB / "index.html").read_text(encoding="utf-8")
        javascript = (WEB / "experience.js").read_text(encoding="utf-8")
        for action in ("navigate", "run", "export", "density"):
            self.assertIn('data-command="' + action + '"', html)
        self.assertIn('id="commandSearch"', html)
        self.assertIn('event.key.toLowerCase() === "k"', javascript)
        self.assertIn('event.key === "ArrowDown"', javascript)
        self.assertIn('event.key === "Enter"', javascript)

    def test_core_assumption_sliders_are_synced_with_numeric_fields(self) -> None:
        javascript = (WEB / "experience.js").read_text(encoding="utf-8")
        for field in ("horizon_days", "simulations", "stress_inflow_haircut", "stress_outflow_multiplier"):
            self.assertIn('name: "' + field + '"', javascript)
        self.assertIn('numberInput.dispatchEvent(new Event("input"', javascript)
        self.assertIn('className = "experience-slider"', javascript)

    def test_scenario_inspector_uses_current_model_result(self) -> None:
        app = (WEB / "app.js").read_text(encoding="utf-8")
        experience = (WEB / "experience.js").read_text(encoding="utf-8")
        self.assertIn('data-scenario-id=' + '"' + '$' + '{escapeXml(scenario.id)}"', app)
        self.assertIn('new CustomEvent("treasure:analysis-rendered"', app)
        self.assertIn('currentAnalysis.scenarios.find', experience)
        self.assertIn('inspectScenario(first.id)', experience)

    def test_compact_preference_and_reduced_motion_are_supported(self) -> None:
        javascript = (WEB / "experience.js").read_text(encoding="utf-8")
        css = (WEB / "experience.css").read_text(encoding="utf-8")
        self.assertIn('localStorage.setItem(storageKey', javascript)
        self.assertIn('prefers-reduced-motion:reduce', css)
        self.assertIn('IntersectionObserver', javascript)


if __name__ == "__main__":
    unittest.main()
