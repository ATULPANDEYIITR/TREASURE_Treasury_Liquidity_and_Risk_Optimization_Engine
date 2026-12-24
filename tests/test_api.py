"""API dispatch and local HTTP integration tests."""

import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src.server import TreasuryRequestHandler, dispatch_api


class ApiDispatchTests(unittest.TestCase):
    def test_health_endpoint(self) -> None:
        status, body = dispatch_api("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["version"], "1.1.0")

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

    def test_optimization_endpoint_returns_selected_reserve(self) -> None:
        status, body = dispatch_api("/api/optimize", {
            "horizon_days": 5, "simulations": 100, "optimization_steps": 10,
        })
        self.assertEqual(status, 200)
        self.assertIn("selected", body)
        self.assertEqual(len(body["frontier"]), 10)


class HttpIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), TreasuryRequestHandler)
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
            self.assertIn('id="risk-intelligence"', html)
            self.assertIn('name="max_buffer_breach_probability"', html)
            self.assertIn('id="scenarioRows"', html)
            self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertIn("frame-ancestors 'none'", response.headers.get("Content-Security-Policy", ""))

    def test_health_is_reachable_over_http(self) -> None:
        with urlopen(self.base_url + "/api/health", timeout=3) as response:
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(body["status"], "ok")
        self.assertEqual(body["version"], "1.1.0")

    def test_json_api_rejects_unsupported_content_type(self) -> None:
        request = Request(self.base_url + "/api/simulate", data=b"{}", headers={"Content-Type": "text/plain"}, method="POST")
        with self.assertRaises(HTTPError) as raised:
            urlopen(request, timeout=3)
        self.assertEqual(raised.exception.code, 415)

    def test_json_api_returns_simulation(self) -> None:
        payload = json.dumps({"horizon_days": 3, "simulations": 100}).encode("utf-8")
        request = Request(self.base_url + "/api/simulate", data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=3) as response:
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 200)
            self.assertEqual(len(body["stress"]["daily_percentiles"]), 3)


if __name__ == "__main__":
    unittest.main()
