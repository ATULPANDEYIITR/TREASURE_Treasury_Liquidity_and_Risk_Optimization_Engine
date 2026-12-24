# TREASURE progress log

## Current development state

TREASURE 1.1.0 advanced-risk analytics is already published on `main`. The current working tree adds version 1.2.0 historical forecast validation/backtesting on top of that release. The pre-backtesting state is preserved on `backup-before-backtesting`, created at commit `b3253db5857f06108a91c4752fed708627025c16`.

## Completed in 1.0.0

- Replaced the starter placeholder with a validated Python treasury liquidity engine.
- Added seeded Monte Carlo daily cash-flow simulations, base/stress scenarios, liquidity percentiles, policy-buffer breach and insolvency probabilities, expected shortfall, and tail shortfall.
- Added incremental cash-buffer optimization and a responsive dashboard with liquidity charts, scenario comparison, reserve frontier, CSV export, and local JSON endpoints.
- Added input bounds, security headers, loopback-only defaults, unit/HTTP integration tests, CI, Docker packaging, and operating/model documentation.
- Hosted CI matrix passed on Python 3.11, 3.12, and 3.13 for the 1.0.0 application source.

## Completed in 1.1.0

- Added policy/severe/inflow-disruption/outflow-spike stress scenarios using common random numbers.
- Added path-level first breach timing, right-censored liquidity survival, cumulative survival probability, and a bucketed liquidity ladder.
- Added configurable buffer-breach, insolvency, and survival guardrails, including fail-closed handling of an unassessable survival horizon.
- Added monotonic reverse-stress bisection and scenario/policy/risk dashboard surfaces.
- Published the advanced-risk release in commit `5a8c838e1ba320a9f79ed7d10b5112a70a1439f0` and updated delivery status in `b3253db5857f06108a91c4752fed708627025c16`.
- Preserved the pre-advanced state on `backup-before-advanced-risk` and the pre-backtesting state on `backup-before-backtesting`.

## Completed locally for 1.2.0

- Added `src/backtesting.py` with strict validation for realized cash and optional archived daily forecast percentiles.
- Added `POST /api/backtest`; it calculates MAE, RMSE, forecast-minus-actual bias, MAPE/sMAPE where defined, P95 absolute error, 90% interval coverage, coverage gap, lower/upper exceptions, and P05/P50/P95 quantile pinball losses.
- Added an archived forecast template download. Users can fill `actual_cash` and upload the same template to compare realized cash against the stored point-in-time P05/median/P95 forecast.
- Added a second explicitly labeled mode for actual-only files. It compares those observations with a fresh seeded simulation and is labeled a calibration diagnostic, not an archived out-of-sample backtest.
- Added CSV parser validation, exact sequential-day/horizon checks, finite/range checks, percentile-order checks, a daily exception table, five summary metrics, and a dedicated backtest report export.
- Advanced the package, health endpoint, response and UI version to 1.2.0.
- Updated README, changelog, plan, architecture, and advanced-risk/backtesting documentation.
- Expanded the regression suite to **65 passing tests**, including archived-forecast validation and actual HTTP requests to `/api/backtest`.

## Local verification in this workspace

- `python -m compileall -q main.py src tests` passed.
- `python -m unittest discover -s tests -v` passed **65 tests** after the final code/UI/documentation changes.
- `node --check web/app.js` passed after the backtesting report-export and template changes.
- The CSV parser smoke test passed BOM, CRLF, and quoted-comma input.
- Static dashboard audit found 47 unique HTML IDs, no duplicate IDs, 39 JavaScript selectors with no missing targets, and all 20 model assumption controls.
- Tests cover validation, metrics, scenario and policy logic, archived forecast percentile order, sequential days, API dispatch, real local HTTP endpoints, and dashboard controls.
- The backtesting endpoint stores no uploaded data; the stateless server computes a response in memory only.

## Backtesting interpretation boundaries

- A genuine historical backtest requires the uploaded archived forecast percentiles and realized cash to refer to the same sequential days, currency, and reporting perimeter. Export the forecast template at forecast issuance and populate actuals after those days have elapsed.
- An actual-only input omits the archived forecast; TREASURE regenerates a seeded simulation from current assumptions. Its output must be treated as a calibration diagnostic, not as a point-in-time out-of-sample backtest.
- The 85%-95% 90%-interval coverage band is a simple review heuristic. Fewer than 30 observations are marked insufficient sample. Neither label constitutes a formal statistical acceptance test.
- The system does not retain forecast vintages or actuals on disk and does not yet implement rolling-origin backtesting, backtest persistence, account-level history, or automated model recalibration.

## Publication and remaining verification

- Final pre-publication verification passed: compile, JavaScript syntax, 65 unit/integration tests, UI integrity audit, two backtest modes through the API, 90-day backtest performance check (about 0.24 seconds for a fresh seeded diagnostic), and a credential-pattern scan with no matches.
- The remote `main` head and `backup-before-backtesting` both still equal `b3253db5857f06108a91c4752fed708627025c16`; publication can use a non-force expected-head update.
- Verify the hosted Python 3.11/3.12/3.13 Actions matrix after the 1.2.0 push. Do not mark it green until all jobs complete successfully.
- A fresh `git clone` remains unavailable from this execution environment because outbound DNS/network access to GitHub is unavailable; repository file and Git ref operations are available through the GitHub connection.
- Managed deployment remains unavailable: no Vercel teams/projects or approved target/credentials were connected. No paid resource was created.
- No release tag will be created unless a supported tag-creation path is available.
- Docker configuration exists, but Docker CLI is not installed in this execution environment, so a local image build cannot be performed here.
