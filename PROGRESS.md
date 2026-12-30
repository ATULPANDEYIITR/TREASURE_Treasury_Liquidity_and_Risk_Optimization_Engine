# TREASURE progress log

## Current development state

TREASURE 1.2.0 historical forecast validation/backtesting remains published on the default branch `main` in commit `a9713425f5f94ee7552001427cd5a4786958c11c`. The pre-backtesting state is preserved on `backup-before-backtesting` at commit `b3253db5857f06108a91c4752fed708627025c16`; the earlier pre-advanced state remains on `backup-before-advanced-risk`.

TREASURE 1.3.0 post-breach recovery analytics is implemented on `feat/treasure-liquidity-recovery-analytics` in draft PR #3. The engine/recovery tests, dashboard/API updates, documentation, CI/version assertion corrections, and backtest report version alignment are separated into five commits. The final branch head is `51c4dfca0f1135337f6e2b0aba76b558a1e53169`. GitHub Actions run `52675269185` completed successfully on Python 3.11, 3.12, and 3.13; every matrix job passed source compilation, `node --check web/app.js`, and the full 69-test suite. Earlier runs exposed stale version expectations and a hard-coded backtest report version; both were corrected before the successful run. The branch remains five commits ahead of `main`, with PR #3 intentionally open as a draft and not merged.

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
- Published the advanced-risk release in commit `5a8c838e1ba320a9f79ed7d10b5112a70a1439f0`.
- The 1.1.0 feature and subsequent CI/documentation runs passed on Python 3.11, 3.12, and 3.13.

## Completed in 1.2.0 historical forecast backtesting

- Added `src/backtesting.py` with strict validation for realized daily cash and optional archived daily forecast percentiles.
- Added `POST /api/backtest`; it calculates MAE, RMSE, forecast-minus-actual bias, MAPE/sMAPE where defined, P95 absolute error, 90% interval coverage, coverage gap, lower/upper exceptions, and P05/P50/P95 quantile pinball losses.
- Added a forecast template download containing day, blank actual_cash, archived P05/median/P95 and currency. Users can fill actual_cash after the matching days elapse and upload it for a true archived-forecast backtest.
- Added a clearly distinguished actual-only mode. It compares observations with a freshly seeded simulation and labels the result as a calibration diagnostic, not archived out-of-sample validation.
- Added CSV parsing, exact sequential-day and horizon checks, currency matching, finite/range validation, percentile-order validation, a daily exception table, expanded metrics, and a backtest-report CSV export.
- Advanced the package, API health response, and dashboard version to 1.2.0.
- Updated README, changelog, plan, architecture, and advanced-risk/backtesting documentation.
- Published 16 source, UI, test and documentation files in commit `c7a81fbce037190c18f096a9c885fbf91c6656e9`.

## Local verification for 1.2.0

- `python -m compileall -q main.py src tests` passed.
- `python -m unittest discover -s tests -v` passed **65 tests**.
- `node --check web/app.js` passed.
- CSV parser smoke test passed BOM, CRLF, and quoted-comma inputs.
- Static dashboard audit found 47 unique HTML IDs, zero duplicate IDs, 39 JavaScript selectors with no missing targets, and all 20 model assumption controls.
- Local HTTP integration tests passed for dashboard, health, simulate, actual-only backtest, and archived-forecast backtest.
- A 90-day, 1,800-path actual-only calibration diagnostic completed in approximately 0.24 seconds in this environment; an archived 90-row forecast comparison completed in under 0.01 seconds.
- Secret-pattern scan found no common private-key or GitHub/AWS credential patterns in the published text files.

## Backtesting interpretation boundaries

- A genuine historical backtest requires archived forecast percentiles and realized cash to refer to the same sequential days, currency, and reporting perimeter. Export the forecast template at forecast issuance and populate actuals after those days have elapsed.
- An actual-only input omits the archived forecast; TREASURE regenerates a seeded simulation from current assumptions. Its output must be treated as a calibration diagnostic, not a point-in-time out-of-sample backtest.
- The 85%-95% 90%-interval coverage band is a simple review heuristic. Fewer than 30 observations are marked insufficient sample. Neither label constitutes a formal statistical acceptance test.
- Uploaded data is handled in memory for the request and is not written to disk. The system does not yet implement rolling-origin validation, backtest persistence, account-level history, or automated model recalibration.

## Hosted CI state

- Advanced-risk commit `5a8c838e1ba320a9f79ed7d10b5112a70a1439f0` passed its hosted three-version matrix.
- The 1.2.0 feature commit `c7a81fbce037190c18f096a9c885fbf91c6656e9` completed GitHub Actions run `51504775900` successfully. Python 3.11, 3.12, and 3.13 all passed, including source compilation and the full test suite.
- The 1.3.0 recovery branch head `51c4dfca0f1135337f6e2b0aba76b558a1e53169` completed GitHub Actions run `52675269185` successfully. All Python 3.11, 3.12, and 3.13 jobs passed source compilation, dashboard JavaScript syntax validation with Node, and all 69 unit/HTTP tests.
- Earlier 1.3.0 CI runs caught stale version assertions and the backtesting module's hard-coded 1.2.0 model label. Both were corrected and the full matrix passed on the later commit.
- The workflow uses per-commit concurrency, `cancel-in-progress: false`, and a 15-minute job timeout.

## Remaining blockers

- A fresh `git clone` remains unavailable from this execution environment because outbound DNS/network access to GitHub is unavailable; remote tree, file contents, commits, and refs were verified through GitHub.
- Managed deployment remains unavailable: no Vercel teams/projects or approved target/credentials were connected. No paid resource was created.
- No release tag was created because the connected GitHub tools expose no tag-creation operation.
- Docker configuration exists, but Docker CLI is not installed in this execution environment, so a local image build could not be performed.

## Next steps

1. Complete review for PR #3; merge only after an independent review and required repository checks.
2. Perform fresh clone-based README verification in an environment with outbound GitHub access.
3. Add rolling-origin model validation only after the forecast-vintage data, date perimeter, privacy boundary, and validation protocol are agreed.
4. Add a production data adapter only after the data owner, source schema, currency/perimeter controls, and deployment target are approved.
