"""API dispatch and local HTTP integration tests."""

import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src.server import TreasuryRequestHandler, dispatch_api
from src.observability import HTTP_METRICS


class ApiDispatchTests(unittest.TestCase):
    def test_health_endpoint(self) -> None:
        status, body = dispatch_api("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["version"], "1.3.0")

    def test_unknown_endpoint(self) -> None:
        status, body = dispatch_api("/api/does-not-exist")
        self.assertEqual(status, 404)
        self.assertEqual(body["error"], "not_found")

    def test_invalid_payload_returns_field_errors(self) -> None:
        status, body = dispatch_api("/api/simulate", {"simulations": 4})
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "validation_error")
        self.assertIn("simulations", body["details"])

    def test_simulation_endpoint_returns_base_and_stress_scenarios(self) -> None:
        status, body = dispatch_api("/api/simulate", {"horizon_days": 5, "simulations": 100})
        self.assertEqual(status, 200)
        self.assertIn("base", body)
        self.assertIn("stress", body)
        self.assertEqual(len(body["base"]["daily_percentiles"]), 5)
        self.assertEqual(len(body["scenarios"]), 4)
        self.assertIn("risk_controls", body)
        self.assertIn("reverse_stress", body)
        self.assertTrue(body["base"]["liquidity_ladder"])

    def test_backtest_endpoint_returns_forecast_accuracy_metrics(self) -> None:
        status, body = dispatch_api("/api/backtest", {
            "horizon_days": 5, "simulations": 100, "actual_cash": [44_000_000] * 5,
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["model_version"], "1.3.0")
        self.assertEqual(body["sample_size"], 5)
        self.assertEqual(body["forecast_source"], "current_seeded_model_simulation")
        self.assertIn("rmse", body["metrics"])
        self.assertEqual(len(body["daily_results"]), 5)

    def test_backtest_endpoint_accepts_archived_forecast_percentiles(self) -> None:
        status, body = dispatch_api("/api/backtest", {
            "horizon_days": 3, "simulations": 100, "actual_cash": [100, 101, 102],
            "forecast_points": [
                {"day": 1, "p05": 90, "median": 100, "p95": 110},
                {"day": 2, "p05": 91, "median": 101, "p95": 111},
                {"day": 3, "p05": 92, "median": 102, "p95": 112},
            ],
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["forecast_source"], "uploaded_historical_forecast")
        self.assertEqual(body["metrics"]["interval_90_coverage"], 1.0)

    def test_backtest_endpoint_rejects_partial_or_invalid_archived_forecast(self) -> None:
        status, body = dispatch_api("/api/backtest", {
            "horizon_days": 2, "simulations": 100, "actual_cash": [100, 101],
            "forecast_points": [{"day": 1, "p05": 90, "median": 100, "p95": 110}],
        })
        self.assertEqual(status, 400)
        self.assertIn("forecast_points", body["details"])

    def test_backtest_endpoint_rejects_incorrect_observation_count(self) -> None:
        status, body = dispatch_api("/api/backtest", {
            "horizon_days": 5, "simulations": 100, "actual_cash": [44_000_000] * 4,
        })
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "validation_error")
        self.assertIn("actual_cash", body["details"])

    def test_backtest_endpoint_requires_actual_cash(self) -> None:
        status, body = dispatch_api("/api/backtest", {"horizon_days": 5, "simulations": 100})
        self.assertEqual(status, 400)
        self.assertIn("actual_cash", body["details"])

    def test_optimization_endpoint_returns_selected_reserve(self) -> None:
        status, body = dispatch_api("/api/optimize", {
            "horizon_days": 5, "simulations": 100, "optimization_steps": 10,
        })
        self.assertEqual(status, 200)
        self.assertIn("selected", body)
        self.assertEqual(len(body["frontier"]), 10)


    def test_readiness_endpoint_reports_dashboard_assets(self) -> None:
        status, body = dispatch_api("/api/health/ready")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ready")
        self.assertEqual(body["checks"]["dashboard_assets"], "ok")


class HttpIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), TreasuryRequestHandler)
        cls.server.analysis_semaphore = threading.BoundedSemaphore(1)
        cls.server.request_timeout_seconds = 10
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_dashboard_is_served_with_security_headers(self) -> None:
        with urlopen(self.base_url + "/", timeout=3) as response:
            html = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertIn("TREASURE", html)
            self.assertIn('href="/experience.css"', html)
            self.assertIn('src="/experience.js"', html)
            self.assertIn('id="commandDialog"', html)
            self.assertIn('id="densityButton"', html)
            self.assertIn('id="scenarioDetail"', html)
            self.assertIn('id="risk-intelligence"', html)
            self.assertIn('name="max_buffer_breach_probability"', html)
            self.assertIn('id="scenarioRows"', html)
            self.assertIn('id="backtestFile"', html)
            self.assertIn('id="backtestButton"', html)
            self.assertIn('id="templateButton"', html)
            self.assertIn('id="backtestExportButton"', html)
            self.assertIn('forecast_p05,forecast_median,forecast_p95', html)
            self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(len(response.headers.get("X-Request-ID", "")), 32)
            self.assertIn("frame-ancestors 'none'", response.headers.get("Content-Security-Policy", ""))

    def test_experience_assets_are_served_from_the_allowlist(self) -> None:
        for path, content_type in (("/experience.css", "text/css"), ("/experience.js", "text/javascript")):
            with self.subTest(path=path), urlopen(self.base_url + path, timeout=3) as response:
                body = response.read()
                self.assertEqual(response.status, 200)
                self.assertGreater(len(body), 1000)
                self.assertIn(content_type, response.headers.get("Content-Type", ""))

    def test_readiness_is_reachable_over_http(self) -> None:
        with urlopen(self.base_url + "/api/health/ready", timeout=3) as response:
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 200)
            self.assertEqual(body["status"], "ready")

    def test_metrics_endpoint_exposes_request_counters(self) -> None:
        HTTP_METRICS.observe("GET", "/api/health", 200, 0.001)
        with urlopen(self.base_url + "/metrics", timeout=3) as response:
            metrics = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertIn("treasure_http_requests_total", metrics)
            self.assertIn('route="/api/health"', metrics)
            self.assertNotIn("authorization", metrics.lower())

    def test_health_is_reachable_over_http(self) -> None:
        with urlopen(self.base_url + "/api/health", timeout=3) as response:
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(body["status"], "ok")
        self.assertEqual(body["version"], "1.3.0")

    def test_json_api_rejects_unsupported_content_type(self) -> None:
        request = Request(self.base_url + "/api/simulate", data=b"{}", headers={"Content-Type": "text/plain"}, method="POST")
        with self.assertRaises(HTTPError) as raised:
            urlopen(request, timeout=3)
        self.assertEqual(raised.exception.code, 415)

    def test_json_api_returns_backtest_report(self) -> None:
        payload = json.dumps({
            "horizon_days": 3, "simulations": 100, "actual_cash": [44_000_000] * 3,
        }).encode("utf-8")
        request = Request(self.base_url + "/api/backtest", data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=5) as response:
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 200)
            self.assertEqual(body["sample_size"], 3)
            self.assertEqual(len(body["daily_results"]), 3)

    def test_json_api_accepts_archived_forecast_percentiles(self) -> None:
        payload = json.dumps({
            "horizon_days": 2, "currency": "INR",
            "actual_cash": [100, 105],
            "forecast_points": [
                {"day": 1, "p05": 90, "median": 100, "p95": 110},
                {"day": 2, "p05": 95, "median": 105, "p95": 115},
            ],
        }).encode("utf-8")
        request = Request(self.base_url + "/api/backtest", data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=3) as response:
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 200)
            self.assertEqual(body["forecast_source"], "uploaded_historical_forecast")
            self.assertEqual(body["metrics"]["interval_90_coverage"], 1.0)

    def test_analysis_admission_returns_retryable_503(self) -> None:
        self.server.analysis_semaphore.acquire()
        try:
            payload = json.dumps({"horizon_days": 1, "simulations": 100}).encode("utf-8")
            request = Request(
                self.base_url + "/api/simulate",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(HTTPError) as raised:
                urlopen(request, timeout=3)
            self.assertEqual(raised.exception.code, 503)
            self.assertEqual(raised.exception.headers.get("Retry-After"), "1")
            body = json.loads(raised.exception.read().decode("utf-8"))
            self.assertEqual(body["error"], "server_busy")
        finally:
            self.server.analysis_semaphore.release()

    def test_json_api_returns_simulation(self) -> None:
        payload = json.dumps({"horizon_days": 3, "simulations": 100}).encode("utf-8")
        request = Request(self.base_url + "/api/simulate", data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=3) as response:
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 200)
            self.assertEqual(len(body["stress"]["daily_percentiles"]), 3)


if __name__ == "__main__":
    unittest.main()
