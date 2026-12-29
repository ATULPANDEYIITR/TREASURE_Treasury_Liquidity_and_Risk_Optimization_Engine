"""Small standard-library HTTP API and static-file server."""

from __future__ import annotations

import json
import mimetypes
import os
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import perf_counter
from typing import Any
from uuid import uuid4

from . import __version__
from .engine import run_analysis, simulate_scenario
from .backtesting import run_backtest, validate_actual_cash, validate_forecast_points
from .models import ModelValidationError, TreasuryAssumptions
from .observability import HTTP_METRICS, normalize_method, normalize_route
from .optimization import optimize_buffer

ROOT = Path(__file__).resolve().parent.parent
WEB_ROOT = ROOT / "web"
MAX_BODY_BYTES = 65_536
DASHBOARD_ASSETS = ("index.html", "app.js", "styles.css", "experience.css", "experience.js")
DEFAULT_MAX_CONCURRENT_ANALYSES = 2
DEFAULT_REQUEST_TIMEOUT_SECONDS = 10
DEFAULT_ANALYSIS_SEMAPHORE = threading.BoundedSemaphore(DEFAULT_MAX_CONCURRENT_ANALYSES)


def _bounded_environment_int(name: str, default: int, minimum: int, maximum: int) -> int:
    """Read a bounded positive integer setting and fail fast on invalid values."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}.") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}.")
    return value


def dispatch_api(path: str, payload: Any = None) -> tuple[int, dict[str, Any]]:
    """Pure API dispatcher, also used by unit tests."""
    if path == "/api/health":
        return 200, {"status": "ok", "service": "TREASURE", "version": __version__}
    if path == "/api/health/ready":
        available = all((WEB_ROOT / filename).is_file() for filename in DASHBOARD_ASSETS)
        if available:
            return 200, {
                "status": "ready",
                "service": "TREASURE",
                "version": __version__,
                "checks": {"dashboard_assets": "ok"},
            }
        return 503, {
            "status": "not_ready",
            "service": "TREASURE",
            "version": __version__,
            "checks": {"dashboard_assets": "unavailable"},
        }
    if path not in {"/api/simulate", "/api/optimize", "/api/backtest"}:
        return 404, {"error": "not_found", "message": "The requested endpoint does not exist."}
    try:
        if path == "/api/backtest":
            if not isinstance(payload, dict) or "actual_cash" not in payload:
                raise ModelValidationError({"actual_cash": "Provide an actual_cash array alongside the forecast assumptions."})
            assumptions_payload = {
                key: value for key, value in payload.items()
                if key not in {"actual_cash", "forecast_points"}
            }
            assumptions = TreasuryAssumptions.from_mapping(assumptions_payload)
            actual_cash = validate_actual_cash(payload["actual_cash"], assumptions.horizon_days)
            if "forecast_points" in payload:
                forecast_points = validate_forecast_points(payload["forecast_points"], assumptions.horizon_days)
                forecast_source = "uploaded_historical_forecast"
            else:
                forecast = simulate_scenario(
                    assumptions, scenario_name="backtest_base", collect_daily=True, retain_samples=False
                )
                forecast_points = forecast["public"]["daily_percentiles"]
                forecast_source = "current_seeded_model_simulation"
            return 200, run_backtest(
                actual_cash, forecast_points, assumptions.currency, forecast_source=forecast_source
            )

        assumptions = TreasuryAssumptions.from_mapping(payload)
        if path == "/api/simulate":
            return 200, run_analysis(assumptions)
        return 200, optimize_buffer(assumptions)
    except ModelValidationError as exc:
        return 400, {"error": "validation_error", "message": "Review the highlighted assumptions.", "details": exc.errors}
    except (ArithmeticError, OverflowError, ValueError) as exc:
        return 422, {"error": "simulation_error", "message": "The model could not process these assumptions safely.", "details": str(exc)}


class TreasuryRequestHandler(BaseHTTPRequestHandler):
    server_version = f"TREASURE/{__version__}"
    sys_version = ""

    def setup(self) -> None:
        super().setup()
        timeout = getattr(self.server, "request_timeout_seconds", 10)
        self.connection.settimeout(timeout)

    def handle_one_request(self) -> None:  # noqa: N802 - stdlib handler interface
        started = perf_counter()
        self._request_id = uuid4().hex
        self._response_status = 500
        try:
            super().handle_one_request()
        finally:
            raw_requestline = getattr(self, "raw_requestline", b"")
            if raw_requestline:
                method = normalize_method(getattr(self, "command", ""))
                route = normalize_route(getattr(self, "path", ""))
                status = getattr(self, "_response_status", 500)
                duration = max(0.0, perf_counter() - started)
                HTTP_METRICS.observe(method, route, status, duration)
                # Deliberately omit client addresses, query strings, and request bodies.
                print(json.dumps({
                    "event": "http.request",
                    "request_id": self._request_id,
                    "method": method,
                    "route": route,
                    "status": status,
                    "duration_ms": round(duration * 1000.0, 3),
                }, separators=(",", ":")), flush=True)

    def send_response(self, code: int, message: str | None = None) -> None:
        self._response_status = code
        super().send_response(code, message)

    def log_message(self, format: str, *args: Any) -> None:
        # The structured access event above is safer than the default raw request log.
        return

    def _headers(self, content_type: str, length: int) -> None:
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Request-ID", getattr(self, "_request_id", ""))
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.send_header("Cache-Control", "no-store")

    def _send_json(
        self, status: int, body: dict[str, Any], *, retry_after: int | None = None
    ) -> None:
        encoded = json.dumps(body, separators=(",", ":"), allow_nan=False).encode("utf-8")
        self.send_response(status)
        self._headers("application/json; charset=utf-8", len(encoded))
        if retry_after is not None:
            self.send_header("Retry-After", str(retry_after))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler interface
        if self.path == "/metrics":
            data = HTTP_METRICS.render_prometheus().encode("utf-8")
            self.send_response(200)
            self._headers("text/plain; version=0.0.4; charset=utf-8", len(data))
            self.end_headers()
            self.wfile.write(data)
            return

        if self.path in {"/api/health", "/api/health/ready"}:
            status, body = dispatch_api(self.path)
            self._send_json(status, body)
            return

        allowed = {
            "/": "index.html",
            "/app.js": "app.js",
            "/styles.css": "styles.css",
            "/experience.css": "experience.css",
            "/experience.js": "experience.js",
        }
        filename = allowed.get(self.path)
        if filename is None:
            self._send_json(404, {"error": "not_found", "message": "The requested resource does not exist."})
            return
        file_path = WEB_ROOT / filename
        try:
            data = file_path.read_bytes()
        except OSError:
            self._send_json(503, {"error": "asset_unavailable", "message": "The dashboard asset is unavailable."})
            return
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        self.send_response(200)
        self._headers(f"{content_type}; charset=utf-8", len(data))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:  # noqa: N802 - stdlib handler interface
        if self.path not in {"/api/simulate", "/api/optimize", "/api/backtest"}:
            self._send_json(404, {"error": "not_found", "message": "The requested endpoint does not exist."})
            return
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            self._send_json(415, {"error": "unsupported_media_type", "message": "Send assumptions as application/json."})
            return
        raw_length = self.headers.get("Content-Length", "")
        try:
            length = int(raw_length)
        except ValueError:
            self._send_json(411, {"error": "length_required", "message": "A valid Content-Length header is required."})
            return
        if length < 0 or length > MAX_BODY_BYTES:
            self._send_json(413, {"error": "payload_too_large", "message": "Request payload exceeds 64 KiB."})
            return
        try:
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8"))
        except TimeoutError:
            self.close_connection = True
            self._send_json(408, {"error": "request_timeout", "message": "The request body was not received before the connection timeout."})
            return
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "invalid_json", "message": "Request body must be valid UTF-8 JSON."})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "invalid_payload", "message": "Request body must be a JSON object."})
            return

        semaphore = getattr(self.server, "analysis_semaphore", DEFAULT_ANALYSIS_SEMAPHORE)
        if not semaphore.acquire(blocking=False):
            self._send_json(
                503,
                {
                    "error": "server_busy",
                    "message": "TREASURE has reached its concurrent analysis limit. Retry shortly.",
                },
                retry_after=1,
            )
            return
        try:
            status, body = dispatch_api(self.path, payload)
            self._send_json(status, body)
        finally:
            semaphore.release()


def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the threaded server with bounded request and analysis resources."""
    class Server(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True
        request_queue_size = 64

        def __init__(self, address: tuple[str, int], handler: type[BaseHTTPRequestHandler]):
            self.request_timeout_seconds = _bounded_environment_int(
                "TREASURE_REQUEST_TIMEOUT_SECONDS",
                DEFAULT_REQUEST_TIMEOUT_SECONDS,
                1,
                120,
            )
            max_analyses = _bounded_environment_int(
                "TREASURE_MAX_CONCURRENT_ANALYSES",
                DEFAULT_MAX_CONCURRENT_ANALYSES,
                1,
                16,
            )
            self.analysis_semaphore = threading.BoundedSemaphore(max_analyses)
            super().__init__(address, handler)

    server = Server((host, port), TreasuryRequestHandler)
    print(f"TREASURE is available at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down TREASURE...")
    finally:
        server.server_close()
