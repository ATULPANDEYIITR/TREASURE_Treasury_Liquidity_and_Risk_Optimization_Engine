"""OpenAPI contract presence and release-version tests."""

import unittest
from pathlib import Path

from src import __version__


class OpenApiContractTests(unittest.TestCase):
    def test_specification_tracks_application_version(self) -> None:
        specification = (Path(__file__).resolve().parents[1] / "docs" / "openapi.yaml").read_text(encoding="utf-8")
        self.assertIn("openapi: 3.1.0", specification)
        self.assertIn(f"version: {__version__}", specification)

    def test_all_http_routes_are_documented(self) -> None:
        specification = (Path(__file__).resolve().parents[1] / "docs" / "openapi.yaml").read_text(encoding="utf-8")
        for route in (
            "/api/health:", "/api/health/ready:", "/metrics:",
            "/api/simulate:", "/api/optimize:", "/api/backtest:",
        ):
            self.assertIn(route, specification)

    def test_capacity_contract_documents_retry_header(self) -> None:
        specification = (Path(__file__).resolve().parents[1] / "docs" / "openapi.yaml").read_text(encoding="utf-8")
        self.assertIn('        "503":', specification)
        self.assertIn("Retry-After:", specification)
        self.assertIn("server_busy", specification)


if __name__ == "__main__":
    unittest.main()
