"""Privacy-safe HTTP telemetry with bounded metric cardinality."""

from __future__ import annotations

from math import isfinite
from threading import Lock
from typing import Any


_ALLOWED_METHODS = frozenset({"GET", "POST"})
_ALLOWED_ROUTES = frozenset({
    "/", "/app.js", "/styles.css", "/api/health", "/api/health/ready",
    "/api/simulate", "/api/optimize", "/api/backtest", "/metrics",
})


def normalize_route(path: str) -> str:
    """Map a request target to a finite route label without query parameters."""
    if not isinstance(path, str):
        return "unmatched"
    route = path.split("?", 1)[0]
    return route if route in _ALLOWED_ROUTES else "unmatched"


def normalize_method(method: str) -> str:
    """Keep method labels bounded even for unsupported HTTP methods."""
    normalized = method.upper() if isinstance(method, str) else ""
    return normalized if normalized in _ALLOWED_METHODS else "OTHER"


class RequestMetrics:
    """Thread-safe counters and latency aggregates for HTTP requests."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._requests: dict[tuple[str, str, int], int] = {}
        self._durations: dict[tuple[str, str], dict[str, float | int]] = {}

    def observe(self, method: str, path: str, status: int, duration_seconds: float) -> None:
        """Record a request without storing its body, query string, or client address."""
        safe_method = normalize_method(method)
        safe_route = normalize_route(path)
        safe_status = status if isinstance(status, int) and 100 <= status <= 599 else 500
        try:
            duration = float(duration_seconds)
        except (TypeError, ValueError, OverflowError):
            duration = 0.0
        if not isfinite(duration) or duration < 0:
            duration = 0.0

        request_key = (safe_method, safe_route, safe_status)
        duration_key = (safe_method, safe_route)
        with self._lock:
            self._requests[request_key] = self._requests.get(request_key, 0) + 1
            aggregate = self._durations.setdefault(
                duration_key, {"count": 0, "sum": 0.0, "max": 0.0}
            )
            aggregate["count"] = int(aggregate["count"]) + 1
            aggregate["sum"] = float(aggregate["sum"]) + duration
            aggregate["max"] = max(float(aggregate["max"]), duration)

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        """Return a stable copy suitable for tests or internal diagnostics."""
        with self._lock:
            requests = [
                {"method": method, "route": route, "status": status, "count": count}
                for (method, route, status), count in sorted(self._requests.items())
            ]
            durations = [
                {
                    "method": method,
                    "route": route,
                    "count": int(values["count"]),
                    "sum": float(values["sum"]),
                    "max": float(values["max"]),
                }
                for (method, route), values in sorted(self._durations.items())
            ]
        return {"requests": requests, "durations": durations}

    def render_prometheus(self) -> str:
        """Render Prometheus text exposition with allowlisted labels only."""
        snapshot = self.snapshot()
        lines = [
            "# HELP treasure_http_requests_total HTTP requests handled by TREASURE.",
            "# TYPE treasure_http_requests_total counter",
        ]
        for item in snapshot["requests"]:
            labels = (
                f'method="{item["method"]}",route="{item["route"]}",'
                f'status="{item["status"]}"'
            )
            lines.append(f'treasure_http_requests_total{{{labels}}} {item["count"]}')

        lines.extend([
            "# HELP treasure_http_request_duration_seconds_sum Total request duration in seconds.",
            "# TYPE treasure_http_request_duration_seconds_sum counter",
            "# HELP treasure_http_request_duration_seconds_count Requests included in duration aggregates.",
            "# TYPE treasure_http_request_duration_seconds_count counter",
            "# HELP treasure_http_request_duration_seconds_max Maximum observed request duration in seconds.",
            "# TYPE treasure_http_request_duration_seconds_max gauge",
        ])
        for item in snapshot["durations"]:
            labels = f'method="{item["method"]}",route="{item["route"]}"'
            lines.append(
                f'treasure_http_request_duration_seconds_sum{{{labels}}} '
                f'{item["sum"]:.9f}'
            )
            lines.append(
                f'treasure_http_request_duration_seconds_count{{{labels}}} '
                f'{item["count"]}'
            )
            lines.append(
                f'treasure_http_request_duration_seconds_max{{{labels}}} '
                f'{item["max"]:.9f}'
            )
        return "\n".join(lines) + "\n"


HTTP_METRICS = RequestMetrics()
