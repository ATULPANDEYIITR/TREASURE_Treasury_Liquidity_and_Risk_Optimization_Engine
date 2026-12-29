# Architecture

## Components

- `main.py` loads the optional local `.env` configuration and starts the HTTP server.
- `src/models.py` validates incoming assumptions and defines supported input bounds.
- `src/engine.py` simulates daily liquidity paths, first-breach timing, survival curves, and liquidity ladders.
- `src/analytics.py` evaluates named stress scenarios, policy guardrails, and reverse-stress thresholds.
- `src/optimization.py` evaluates candidate incremental buffers on one shared stressed sample set.
- `src/backtesting.py` validates realized daily cash and archived forecast percentiles, then calculates error, coverage, exception, and quantile-loss metrics.
- `src/server.py` exposes the JSON API, checks dashboard readiness, applies bounded analysis admission and socket timeouts, and serves only known dashboard assets.
- `src/observability.py` records bounded-cardinality request counters and latency aggregates for Prometheus exposition.
- `web/` contains the responsive dashboard and client-side rendering logic.
- `tests/` contains standard-library unit and HTTP integration tests.

## Request flow

1. The browser posts assumptions to a same-origin API endpoint.
2. The server checks the HTTP media type and request size.
3. `TreasuryAssumptions.from_mapping` rejects unknown keys, unsupported types, non-finite values, and out-of-range inputs.
4. The engine runs bounded Monte Carlo paths and produces JSON-safe summaries.
5. Advanced analytics reuses common random numbers across scenario profiles, evaluates policy guardrails, and runs bounded reverse-stress bisection.
6. The browser renders the percentile envelope, scenario matrix, policy checks, liquidity ladder, reverse-stress result, and reserve frontier; no charting CDN is required.

## Operational controls

Each request receives an opaque correlation ID. Structured access events omit request bodies, query strings, IP addresses, and financial inputs. Process-local metrics are exposed at `/metrics`; they reset on restart and are not durable audit records. The API bounds active analyses and request-read timeouts, and responds with HTTP 503 plus `Retry-After` when capacity is exhausted.

## State and data handling

The service is stateless. It does not store requests, uploaded actuals, or backtest results on disk, connect to external financial systems, or issue payments. A fixed seed makes a given model run reproducible. The base and stress cases reuse the same random sequence to isolate the impact of the stress multipliers.

## Trust boundaries

The browser is untrusted. Server-side model validation is authoritative. Static paths are allowlisted rather than joined from arbitrary request paths. JSON request bodies are capped at 64 KiB. The default server bind address is loopback. The built-in server is not an internet-facing application server and does not provide identity, TLS, rate limiting, or audit-grade logging.
