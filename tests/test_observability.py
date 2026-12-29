"""Privacy and concurrency tests for HTTP telemetry."""

import threading
import unittest

from src.observability import RequestMetrics, normalize_method, normalize_route


class RequestMetricsTests(unittest.TestCase):
    def test_route_normalization_discards_query_strings(self) -> None:
        self.assertEqual(normalize_route("/api/health?token=do-not-record"), "/api/health")
        self.assertEqual(normalize_route("/private/customer/123"), "unmatched")

    def test_method_normalization_bounds_cardinality(self) -> None:
        self.assertEqual(normalize_method("get"), "GET")
        self.assertEqual(normalize_method("PATCH"), "OTHER")

    def test_metrics_record_counts_and_durations(self) -> None:
        metrics = RequestMetrics()
        metrics.observe("GET", "/api/health", 200, 0.125)
        metrics.observe("GET", "/api/health", 200, 0.075)
        snapshot = metrics.snapshot()
        self.assertEqual(snapshot["requests"][0]["count"], 2)
        self.assertEqual(snapshot["durations"][0]["count"], 2)
        self.assertAlmostEqual(snapshot["durations"][0]["sum"], 0.2)
        self.assertAlmostEqual(snapshot["durations"][0]["max"], 0.125)

    def test_metric_output_does_not_include_query_values(self) -> None:
        metrics = RequestMetrics()
        metrics.observe("GET", "/api/health?account=confidential", 200, 0.01)
        output = metrics.render_prometheus()
        self.assertIn('route="/api/health"', output)
        self.assertNotIn("confidential", output)
        self.assertNotIn("account", output)

    def test_concurrent_observations_are_not_lost(self) -> None:
        metrics = RequestMetrics()
        workers = [
            threading.Thread(
                target=lambda: [metrics.observe("POST", "/api/simulate", 200, 0.01) for _ in range(100)]
            )
            for _ in range(8)
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
        snapshot = metrics.snapshot()
        self.assertEqual(snapshot["requests"][0]["count"], 800)


if __name__ == "__main__":
    unittest.main()
