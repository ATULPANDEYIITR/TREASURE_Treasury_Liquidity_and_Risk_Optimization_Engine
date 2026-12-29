# Operations and runtime hardening

## Health and readiness

- `GET /api/health` is a liveness response. It confirms that the process can answer HTTP requests.
- `GET /api/health/ready` verifies that `index.html`, `app.js`, and `styles.css` are present. A missing asset returns HTTP 503.
- Readiness does not validate a bank, ERP, market-data feed, database, or identity provider. TREASURE does not configure those integrations.

## Request correlation and logs

Every handled request receives a random 32-character hexadecimal `X-Request-ID` response header. The server writes one JSON access event to standard output with `event`, `request_id`, `method`, `route`, `status`, and `duration_ms`. Request bodies, query strings, client IP addresses, and financial input values are intentionally excluded. These logs are operational diagnostics, not a durable or audit-grade event record.

## Prometheus metrics

Scrape `GET /metrics` from a trusted network. It emits:

- `treasure_http_requests_total`: request counter labelled by bounded method, route, and status.
- `treasure_http_request_duration_seconds_sum`: cumulative request duration.
- `treasure_http_request_duration_seconds_count`: observations in the duration aggregate.
- `treasure_http_request_duration_seconds_max`: maximum duration for each method and route.

Metric state is held in process memory and resets on restart. Labels are allowlisted and contain no query strings or user-supplied identifiers. There is no built-in metrics authentication. Restrict access through loopback binding, firewall policy, or an authenticated reverse proxy; do not publish the endpoint to the public internet.

## Capacity settings

| Environment variable | Default | Accepted range | Behaviour |
|---|---:|---:|---|
| `TREASURE_MAX_CONCURRENT_ANALYSES` | 2 | 1–16 | Bounds concurrent simulation, optimization, and backtesting requests. Excess requests receive HTTP 503 and `Retry-After: 1`. |
| `TREASURE_REQUEST_TIMEOUT_SECONDS` | 10 | 1–120 | Sets the socket read timeout for each client connection. |

Invalid values fail startup rather than silently falling back. The HTTP listen backlog is bounded to 64 pending connections. This does not turn the built-in HTTP server into an internet-facing production application server.

## Safe deployment boundary

TREASURE remains a stateless decision-support workbench. It does not provide authentication, authorization, TLS termination, durable audit storage, database persistence, live financial-system integration, or high-availability failover. Keep the default bind address at `127.0.0.1`. For shared use, deploy behind a maintained TLS reverse proxy with authentication, network restrictions, central log retention, monitoring, backups for any separately managed data, and an operational incident process.

Readiness and metrics are operational signals, not a substitute for independent model validation or treasury control approval. Do not use illustrative outputs as approved payment, funding, investment, or regulatory decisions.
