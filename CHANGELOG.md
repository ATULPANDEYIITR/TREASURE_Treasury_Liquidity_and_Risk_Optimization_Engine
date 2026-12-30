# Changelog

## 1.3.0 — 2026-12-30: Liquidity recovery analytics

- Added path-level total days below the minimum cash buffer and longest consecutive breach duration.
- Added first post-breach recovery timing and recovery probability conditional on a path breaching the policy floor.
- Exposed recovery diagnostics in the simulation API and a dedicated responsive dashboard section, including explicit not-applicable states.
- Added deterministic engine and API regression tests for recovered, unrecovered, and no-breach paths.
- Advanced the package, API server, and dashboard version to 1.3.0.

## 1.0.0 — 2026-12-24

- Replaced the initialization placeholder with a validated treasury liquidity model.
- Added seeded Monte Carlo cash forecasting, paired base/stress scenarios, and liquidity risk measures.
- Added incremental cash-buffer optimization using a documented carry/funding cost objective.
- Added a responsive browser dashboard with SVG charting and CSV export.
- Added local JSON APIs, request validation and bounds, security headers, and health check.
- Added unit and HTTP integration tests, GitHub Actions CI, Docker packaging, and operating/model documentation.

## 1.1.0 — 2026-12-24: Advanced liquidity risk analytics

- Added multi-scenario stress library: policy stress, severe liquidity squeeze, inflow disruption, and outflow spike.
- Added first-breach timing, right-censored liquidity survival statistics, and standard time-bucket liquidity ladder.
- Added configurable policy guardrails for buffer-breach probability, insolvency probability, and survival probability.
- Added monotonic reverse-stress bisection to estimate the joint inflow/outflow shock that reaches the buffer-breach limit.
- Added an advanced risk dashboard and expanded CSV export for daily forecast, ladder, and scenario outputs.
- Expanded test coverage to 39 tests and advanced the engine/API version to 1.1.0.


## 1.2.0 — 2026-12-24: Historical forecast backtesting

- Added a bounded historical backtesting module for realized daily closing cash and archived forecast percentile series.
- Added archived forecast template download and CSV upload to the dashboard, with sequential day, exact-horizon, finite-value, currency/perimeter, and percentile-order guidance.
- Added MAE, RMSE, forecast bias, MAPE/sMAPE, P95 absolute error, 90% coverage, lower/upper exceptions, and quantile pinball loss metrics.
- Added `POST /api/backtest` with strict input validation; actual-only requests are labeled as seeded calibration diagnostics rather than archived forecast backtests.
- Added unit, dispatch, and local HTTP tests for historical actuals and archived forecast validation.
- Advanced the application/API version to 1.2.0.
