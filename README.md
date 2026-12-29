# TREASURE — Treasury Liquidity & Risk Optimization Engine

**TREASURE 1.3.0** is a self-contained treasury decision-support workbench for projecting daily cash positions, testing adverse flow conditions, and evaluating incremental liquidity reserves. It combines a reproducible Monte Carlo engine, a stress-case cost frontier, a small JSON API, and a responsive browser dashboard.

> **Important:** TREASURE is an illustrative planning model. It is not a bank-connectivity product, accounting ledger, payment execution system, regulated capital model, investment recommendation, or guarantee of future liquidity. Validate assumptions and outputs independently before operational or financial use.

## What it does

- **Liquidity forecast:** simulate daily cash paths from opening cash, expected inflows/outflows, volatility, and a selected horizon.
- **Risk snapshot:** estimate ending-cash percentiles, minimum-cash percentiles, policy-buffer breach probability, insolvency probability, expected buffer shortfall, and 95th-percentile shortfall.
- **Stress testing:** evaluate policy stress, severe liquidity squeeze, inflow disruption, and outflow spike using common random numbers for comparable scenario attribution.
- **Liquidity survival:** estimate first buffer-breach and insolvency days, right-censored survival horizons, and a 1/7/14/30/60/90-day liquidity ladder (clipped to the chosen horizon).
- **Policy monitoring:** test severe-scenario breach probability, insolvency probability, and target survival probability against configurable guardrails.
- **Reverse stress testing:** use a deterministic bisection search to approximate the smallest joint inflow haircut/outflow multiplier that reaches the configured buffer-breach limit.
- **Reserve optimization:** evaluate a configurable grid of additional cash reserves and select the lowest modeled combination of reserve carry cost and expected stressed funding cost.
- **Historical forecast backtesting:** compare actual daily closing cash with archived P05/median/P95 forecasts; measure MAE, RMSE, forecast bias, MAPE/sMAPE, P95 absolute error, 90% interval coverage, pinball loss, and lower/upper exceptions.
- **Interactive dashboard:** responsive midnight/teal/indigo UI, quick-adjust sliders, searchable command palette, keyboard navigation, scenario drill-down, persistent compact view, API readiness indicator, SVG liquidity range chart, policy monitor, reserve frontier, backtesting diagnostics, and CSV export.
- **Local JSON API:** health, simulation, reserve optimization, and backtesting endpoints.
- **Lightweight delivery:** Python standard library only; no database, API key, external data feed, or third-party Python package required.

## Quick start

Requirements: Python 3.11 or newer.

```bash
python main.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

The server binds to `127.0.0.1` by default. Press `Ctrl+C` to stop it.

### Configuration

Copy `.env.example` to `.env` and edit the values as required. The launcher reads `TREASURE_HOST`, `TREASURE_PORT`, `TREASURE_MAX_CONCURRENT_ANALYSES`, and `TREASURE_REQUEST_TIMEOUT_SECONDS` from `.env`; existing shell environment variables take precedence.

| Variable | Default | Description |
|---|---|---|
| `TREASURE_HOST` | `127.0.0.1` | Bind address. Keep local unless protected by an authenticated reverse proxy. |
| `TREASURE_PORT` | `8000` | TCP port, from 1 to 65535. |
| `TREASURE_MAX_CONCURRENT_ANALYSES` | `2` | Concurrent CPU-intensive API analyses, from 1 to 16. Excess requests receive HTTP 503 with `Retry-After`. |
| `TREASURE_REQUEST_TIMEOUT_SECONDS` | `10` | Socket read timeout, from 1 to 120 seconds. |

You can also set values directly in the shell:

```bash
TREASURE_HOST=127.0.0.1 TREASURE_PORT=8000 python main.py
```

On Windows PowerShell:

```powershell
$env:TREASURE_HOST = "127.0.0.1"
$env:TREASURE_PORT = "8000"
python main.py
```

## Using the dashboard

See the [Dashboard user guide](docs/USER_GUIDE.md) for the command palette, synchronized quick-adjust sliders, scenario inspector, compact view, mobile navigation, and keyboard accessibility.


1. Review the opening cash and minimum cash buffer.
2. Set expected daily inflows/outflows and their coefficients of variation (CV).
3. Choose the forecast horizon and Monte Carlo path count.
4. Set the stress inflow haircut and outflow multiplier.
5. Open **Advanced optimization and risk guardrails** to change carry cost, funding cost, reserve search range, policy thresholds, survival requirements, grid steps, and random seed.
6. Run the analysis. The dashboard refreshes the base/stress comparison and reserve search.
7. Use **Export forecast as CSV** to export the daily forecast, liquidity ladder, and scenario comparison in one report.
8. For historical backtesting, download the **forecast template**, fill its `actual_cash` column with the realized closing balance for each matching day, and upload it. Keep the archived forecast percentile columns unchanged.

The template matches the active forecast horizon. Use the same currency, reporting perimeter, and day alignment for the forecast and actual values. For at least 30 observations, the dashboard can classify the 90% interval coverage against a simple 85%-95% review band; shorter samples are flagged as insufficient.

All monetary inputs in a run must use the same currency. The currency selector changes labels and formatting only; it does not perform foreign-exchange conversion.

## API reference

The machine-readable contract is available in [OpenAPI 3.1](docs/openapi.yaml). All endpoints are served from the same origin. JSON requests must use `Content-Type: application/json`. Request bodies are limited to 64 KiB.

### `GET /api/health`

Returns service status and engine version.

### `GET /api/health/ready`

Checks that the dashboard's required static assets are available. This is a local application-readiness check, not a check of external banking or market-data systems.

### `GET /metrics`

Exposes privacy-safe Prometheus text metrics for request counts and latency aggregates. Metrics are held in memory and reset when the process restarts. The endpoint has no built-in authentication; keep it on a trusted network or protect it at the reverse proxy.

### `POST /api/simulate`

Accepts a JSON object containing any subset of the assumptions below. Omitted values use the dashboard defaults.

```json
{
  "opening_cash": 45000000,
  "minimum_cash_buffer": 25000000,
  "daily_inflow": 980000,
  "daily_outflow": 1000000,
  "inflow_volatility": 0.18,
  "outflow_volatility": 0.15,
  "horizon_days": 90,
  "simulations": 1800,
  "stress_inflow_haircut": 0.25,
  "stress_outflow_multiplier": 1.15,
  "max_buffer_breach_probability": 0.05,
  "max_insolvency_probability": 0.005,
  "minimum_survival_days": 30,
  "minimum_survival_probability": 0.95,
  "currency": "INR",
  "seed": 42
}
```

Returns `base` and `stress` scenario summaries, a four-case `scenarios` matrix, `risk_controls`, `reverse_stress`, daily 5th/50th/95th percentile cash points, the liquidity ladder, survival statistics, validated assumptions, model version, and methodology note.

### `POST /api/optimize`

Accepts the same assumption object. Returns a `frontier` containing the reserve candidate, expected shortfall, 95% tail shortfall, residual breach probability, carry cost, expected funding cost, and total modeled cost. `selected` is the lowest-cost candidate on the configured grid.

### `POST /api/backtest`

Accepts the model assumptions plus an `actual_cash` array containing one daily realized closing cash balance per forecast day. Include `forecast_points` for a true archived-forecast backtest. Each forecast row must have a sequential integer `day` and validated `p05`, `median`, and `p95` values.

```json
{
  "currency": "INR",
  "horizon_days": 3,
  "simulations": 100,
  "actual_cash": [44000000, 43800000, 44200000],
  "forecast_points": [
    {"day": 1, "p05": 43000000, "median": 44000000, "p95": 45000000},
    {"day": 2, "p05": 42900000, "median": 43900000, "p95": 44900000},
    {"day": 3, "p05": 43100000, "median": 44100000, "p95": 45100000}
  ]
}
```

When `forecast_points` is supplied, TREASURE compares actuals with those archived percentiles. When it is omitted, the API creates a fresh seeded model simulation and labels the output as a calibration diagnostic, not an archived point-in-time backtest. The response includes MAE, RMSE, forecast-minus-actual bias, MAPE/sMAPE where defined, P95 absolute error, empirical 90% interval coverage, coverage gap, lower/upper exception counts and rates, quantile pinball losses, and daily exception records. Fewer than 30 observations are always labeled insufficient sample.

### Input limits

| Input | Supported range |
|---|---:|
| Opening cash, daily inflow/outflow, additional reserve | Greater than 0 and at most 1,000,000,000,000 |
| Minimum cash buffer | 0 to 1,000,000,000,000 |
| Flow volatility (CV) | 0 to 1.5 |
| Forecast horizon | 1 to 365 days |
| Simulation paths | 100 to 10,000 |
| Stress inflow haircut | 0 to 1 |
| Stress outflow multiplier | 1 to 5 |
| Annual opportunity cost rate | 0 to 1 |
| Annual funding cost rate | 0 to 2 |
| Optimization steps | 10 to 80 |
| Currency | INR, USD, EUR, GBP, AED, SGD |
| Random seed | 0 to 4,294,967,295 |

Unknown fields, non-finite values, invalid types, and out-of-range values are rejected with a structured validation response.

## Advanced risk analytics

The advanced risk layer evaluates four explicitly named scenarios: configured policy stress, severe liquidity squeeze, inflow disruption, and outflow spike. Each scenario uses the same seeded daily random stream, while scenario-specific haircuts, outflow multipliers, and volatility multipliers alter the cash-flow assumptions.

The severe-liquidity case is checked against three configurable controls: maximum buffer-breach probability, maximum insolvency probability, and minimum survival probability through the required survival day. If the chosen forecast horizon is shorter than the requested survival period, that check is marked **not assessed** and fails closed rather than passing on incomplete evidence.

The reverse-stress solver holds random shocks and flow volatility fixed while increasing the inflow haircut and outflow multiplier together. A bisection search finds an approximate minimum severity multiplier at which the buffer-breach limit is reached. This is a reproducible sensitivity threshold, not a probability forecast or a full reverse-stress governance exercise.

The liquidity ladder reports cash percentiles and cumulative breach probability at standard day buckets, clipped to the selected forecast horizon. The expanded CSV export includes daily forecast rows, ladder rows, and scenario rows.

See [Advanced risk analytics](docs/ADVANCED_RISK_ANALYTICS.md) for definitions, controls, and interpretation guidance.

## Model and methodology

The engine uses mean-preserving lognormal daily flow draws. For a flow with arithmetic mean `m` and coefficient of variation `CV`, the log-space standard deviation is `sqrt(log(1 + CV²))` and the log-space mean is adjusted so the sampled arithmetic mean remains `m`. Inflow and outflow shocks include a shared systemic component with opposite liquidity effects, plus independent residual shocks. The base and stress cases use the same random seed for paired path comparisons.

For each path, the engine records daily cash balances, the ending balance, and the path low-watermark. Buffer breach means the path minimum falls below the configured minimum cash buffer. Insolvency means the path minimum is negative. The optimizer adds candidate reserves to each stressed path's low-watermark and evaluates expected shortfall and its worst-5% average.

The optimization objective is a simplified horizon-scaled cost:

`reserve × annual opportunity cost × horizon / 365 + expected shortfall × annual funding cost × horizon / 365`

This is a transparent screening objective, not a complete treasury transfer-pricing or liquidity-risk methodology. See [Model assumptions](docs/MODEL_ASSUMPTIONS.md) for limitations and [Architecture](docs/ARCHITECTURE.md) for service boundaries.

## Tests and quality checks

No dependency installation is required.

```bash
python -m compileall -q main.py src tests
python -m unittest discover -s tests -v
```

The test suite covers input validation and policy bounds, deterministic simulation, first-breach timing, survival/ladder metrics, multi-scenario evaluation, reverse-stress reproducibility, policy checks, reserve-frontier selection, backtest validation and error metrics, archived-forecast interval coverage, API dispatch, local HTTP routes, and security headers.

GitHub Actions runs compile checks and the test suite on Python 3.11, 3.12, and 3.13 for pushes and pull requests targeting `main`.

## Docker

Build and run locally:

```bash
docker build -t treasure:local .
docker run --rm -p 127.0.0.1:8000:8000 treasure:local
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000). The container runs as a non-root user and includes a health check. The published host port is bound to loopback in this example.

## Architecture

```text
Browser UI (HTML / CSS / JavaScript)
             │ same-origin JSON
             ▼
     Python HTTP server
       ┌─────┼───────────┐
       ▼     ▼           ▼
  Monte Carlo  Reserve   Backtesting
  cash engine  optimizer  metrics
       └─────┬───────────┘
             ▼
       Validated assumptions
```

The system is intentionally stateless. It does not persist submitted assumptions or generated results. No live banking, ERP, market-data, or identity provider connection is configured.

## Security and deployment notes

- The default listener is loopback-only (`127.0.0.1`).
- The API accepts same-origin JSON only, caps request bodies at 64 KiB, rejects unknown fields, and validates all numeric ranges server-side.
- Responses set content-type sniffing, framing, referrer, and content-security policies. Static assets are served from a fixed allowlist.
- No secrets, customer records, or production resources are required.
- The built-in server has no user authentication, TLS termination, or audit-grade logging. It bounds concurrent analyses and socket read timeouts, emits request IDs and privacy-safe operational logs, and exposes in-memory metrics. Do **not** expose it directly to the public internet. For shared deployment, place it behind an authenticated, TLS-enabled reverse proxy with network controls and operational monitoring. Do not expose `/metrics` publicly.
- Monetary values are model inputs only. Validate them against approved treasury data sources and policy owners before use.

## Operations

See [Operational guide](docs/OPERATIONS.md) for readiness checks, Prometheus metrics, request-log fields, capacity settings, and safe deployment guidance.

## Troubleshooting

| Symptom | Resolution |
|---|---|
| Port already in use | Set `TREASURE_PORT` to an available port or use `--port`. |
| Dashboard cannot reach API | Open the same host and port printed by the launcher; avoid opening `index.html` as a local file. |
| Validation error | Check supported numeric ranges and ensure values are numbers, not strings. |
| Slow calculation | Reduce simulation paths or horizon; the app caps both to prevent unbounded work. |
| `.env` changes seem ignored | A shell environment variable overrides the `.env` file. Remove the shell override or change it. |
| Docker is not available | Run directly with Python 3.11 or newer; Docker is optional. |

## Project status

The application is a local, self-contained decision-support workbench with automated tests and a CI workflow. Backtesting is only meaningful when archived forecast percentiles and realized observations are date-aligned and use the same currency/reporting perimeter. The actual-only API mode is explicitly labeled as a freshly seeded calibration diagnostic, not archived out-of-sample validation. Production integration, independent model validation, authentication, audit logging, live data ingestion, and deployment to a managed environment are intentionally not represented as completed features.
