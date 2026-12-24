# TREASURE progress log

## Current state

TREASURE 1.1.0 advanced liquidity-risk analytics is published on the default branch `main` in commit `5a8c838e1ba320a9f79ed7d10b5112a70a1439f0`. GitHub confirms this commit is the current branch head and the expected 35-entry repository tree is present. The original starter baseline remains on `backup-before-agent`; the 1.0.0 application state is preserved on `backup-before-advanced-risk`.

## Completed in 1.0.0

- Replaced the starter placeholder with a validated Python treasury liquidity engine.
- Added seeded Monte Carlo daily cash-flow simulations, base and policy stress cases, liquidity percentiles, buffer-breach and insolvency probabilities, expected shortfall and tail shortfall.
- Added cash-buffer cost-grid optimization.
- Added a responsive browser dashboard with SVG liquidity charts, scenario comparison, reserve frontier, currency formatting, and CSV export.
- Added local JSON APIs, input bounds, static asset allowlisting, response security headers, and loopback-only default binding.
- Added standard-library tests, GitHub Actions CI for Python 3.11/3.12/3.13, Docker packaging, `.env.example`, README, plan, changelog, and model/architecture docs.
- Hosted CI run `51501736923` passed on Python 3.11, 3.12, and 3.13 for the 1.0.0 application source. The CI-concurrency correction run `51501931982` also passed for all three supported versions.

## Completed in 1.1.0 advanced-risk development

- Added a scenario library with policy stress, severe liquidity squeeze, inflow disruption, and outflow spike. Common random numbers support comparisons against the same daily shock paths.
- Added path-level first buffer-breach and insolvency days, right-censored survival measures, survival probabilities, and a standard liquidity ladder (1/7/14/30/60/90-day buckets clipped to the selected horizon).
- Added configurable controls for maximum buffer-breach probability, maximum insolvency probability, minimum survival days, and minimum survival probability.
- Added fail-closed policy behavior when the requested survival day is beyond the selected forecast horizon; the control is not assessed and is marked as a breach rather than passed.
- Added reverse-stress bisection to estimate the minimum joint inflow haircut/outflow multiplier reaching the buffer-breach threshold. Volatility and random shocks remain fixed so cash paths are monotonic in severity.
- Added scenario deltas versus base case, a policy guardrail dashboard, reverse-stress readout, scenario matrix, time-bucket ladder, and a multi-section CSV report.
- Advanced the application/API version to `1.1.0` and added `docs/ADVANCED_RISK_ANALYTICS.md`.
- Expanded the test suite to 39 tests, including policy bounds, survival behavior, scenario comparisons, reverse-stress boundary conditions, pathwise monotonicity, and API/dashboard integration.
- Published the 21 changed/new source, UI, test and documentation files directly to `main` in commit `5a8c838e1ba320a9f79ed7d10b5112a70a1439f0` using a non-force expected-head update.

## Local verification for 1.1.0

- `python -m compileall -q main.py src tests` passed.
- `python -m unittest discover -s tests -v` passed **39 tests**.
- `node --check web/app.js` passed.
- Static dashboard inspection found no duplicate IDs, no missing JavaScript-selected IDs, and no missing assumption controls.
- Default local analysis returned four scenarios, three policy checks, reverse-stress output, and six liquidity buckets in approximately 3.0 seconds. Reserve optimization completed in approximately 0.24 seconds in this execution environment.
- The test suite includes actual local HTTP requests for the dashboard, health endpoint, and simulation API.
- Secret-pattern scan returned no matching private-key or common GitHub/AWS credential patterns before publication.

## Hosted CI state

- Advanced-risk commit `5a8c838e1ba320a9f79ed7d10b5112a70a1439f0` triggered Actions run `51503536661`.
- The Python 3.11, 3.12, and 3.13 jobs were queued at the most recent check. Hosted verification is pending; do not mark this commit green until each matrix job completes successfully.
- The commit-specific concurrency policy remains enabled with `cancel-in-progress: false` and a 15-minute per-job timeout.

## Model safeguards and limitations

- Scenario severities are transparent deterministic sensitivity assumptions; they are not calibrated event probabilities.
- Policy thresholds are example user inputs; they are not automatically regulatory, bank-specific, or board-approved limits.
- Reverse stress holds volatility fixed to preserve monotonicity; its bisection result is approximate and limited to a severity ceiling of four.
- Monetary inputs use one selected currency; the UI formats currency but does not convert FX.
- Live bank feeds, settlement calendars, legal-entity/account structures, committed facilities, historical backtesting, and model calibration are not implemented.

## Remaining verification / blockers

- Verify hosted CI run `51503536661` and remediate any actual failure without weakening tests.
- A fresh `git clone` remains unavailable from this execution environment because outbound DNS/network access to GitHub is unavailable; remote tree and file contents were verified through GitHub.
- Managed deployment remains unavailable: no Vercel teams/projects or approved target/credentials were connected. No paid resource was created.
- No release tag was created because the available GitHub connection does not expose a tag-creation action.
- Docker configuration exists, but Docker CLI is not installed in this execution environment, so a local image build was not run.

## Next steps

1. Verify the 1.1.0 Python 3.11/3.12/3.13 hosted matrix.
2. Perform fresh clone-based README verification where outbound GitHub access is available.
3. Add an approved data adapter and forecast-backtesting layer only after a source-data owner, schema, privacy boundary, and deployment target are established.
