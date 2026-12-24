# Changelog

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
