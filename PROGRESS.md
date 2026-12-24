# TREASURE progress log

## Current state

The 1.1.0 advanced-risk implementation is complete locally and is ready for publication. The current remote baseline is `08805d4452a3fb316bbf5bca8c67585aa6c3ee53` on `main`. The original repository baseline is preserved on `backup-before-agent`; the pre-advanced application state is preserved on `backup-before-advanced-risk`.

## Completed in 1.0.0

- Replaced the starter placeholder with a validated Python treasury liquidity engine.
- Added seeded Monte Carlo daily cash-flow simulations, base and policy stress cases, liquidity percentiles, buffer-breach and insolvency probabilities, expected shortfall and tail shortfall.
- Added cash-buffer cost-grid optimization.
- Added a responsive browser dashboard with SVG liquidity charts, scenario comparison, reserve frontier, currency formatting, and CSV export.
- Added local JSON APIs, input bounds, static asset allowlisting, response security headers, and loopback-only default binding.
- Added standard-library tests, GitHub Actions CI for Python 3.11/3.12/3.13, Docker packaging, `.env.example`, README, plan, changelog, and model/architecture docs.
- Hosted CI run `51501736923` passed on Python 3.11, 3.12, and 3.13 for the application source.

## Completed in 1.1.0 advanced-risk development

- Added a scenario library with policy stress, severe liquidity squeeze, inflow disruption, and outflow spike. Common random numbers support comparisons against the same daily shock paths.
- Added path-level first buffer-breach and insolvency days, right-censored survival measures, survival probabilities, and a standard liquidity ladder (1/7/14/30/60/90-day buckets clipped to the selected horizon).
- Added configurable controls for maximum buffer-breach probability, maximum insolvency probability, minimum survival days, and minimum survival probability.
- Added fail-closed policy behavior when the requested survival day is beyond the selected forecast horizon; the control is not assessed and is marked as a breach rather than passed.
- Added reverse-stress bisection to estimate the minimum joint inflow haircut/outflow multiplier reaching the buffer-breach threshold. Volatility and random shocks remain fixed so cash paths are monotonic in severity.
- Added scenario deltas versus base case, a policy guardrail dashboard, reverse-stress readout, scenario matrix, time-bucket ladder, and a multi-section CSV report.
- Advanced the application/API version to `1.1.0` and added `docs/ADVANCED_RISK_ANALYTICS.md`.
- Expanded the suite to 39 tests, including policy bounds, survival behavior, scenario comparisons, reverse-stress boundary conditions, pathwise monotonicity, and API/dashboard integration.

## Local verification for 1.1.0

- `python -m compileall -q main.py src tests` passed.
- `python -m unittest discover -s tests -v` passed **39 tests**.
- `node --check web/app.js` passed.
- Static dashboard inspection found no duplicate IDs, no missing JS-selected IDs, and no missing assumption controls.
- Default local analysis returned four scenarios, three policy checks, reverse-stress output, and six liquidity buckets in approximately 3.0 seconds. Reserve optimization completed in approximately 0.24 seconds in this execution environment.
- The test suite includes actual local HTTP requests for the dashboard, health endpoint, and simulation API.

## Model safeguards and limitations

- Scenario severities are transparent deterministic sensitivity assumptions; they are not calibrated event probabilities.
- Policy thresholds are example user inputs; they are not automatically regulatory, bank-specific, or board-approved limits.
- Reverse stress holds volatility fixed to preserve monotonicity; its bisection result is approximate and limited to a severity ceiling of four.
- Monetary inputs use one selected currency; the UI formats currency but does not convert FX.
- Live bank feeds, settlement calendars, legal-entity/account structures, committed facilities, historical backtesting, and model calibration are not implemented.

## Publication and remaining verification

- A safety branch named `backup-before-advanced-risk` was created at the current 1.0.0 `main` head before advanced changes.
- The 1.1.0 changes are not yet published. A final secret-pattern scan, remote-head check, and diff review are required before a non-force `main` update.
- A fresh `git clone` remains unavailable from this execution environment because outbound DNS/network access to GitHub is unavailable; repository reads/writes are available through the GitHub connector.
- Verify the hosted three-version CI matrix after the 1.1.0 commit. Do not mark it green until the run completes.
- Managed deployment remains unavailable: no Vercel teams/projects or approved target/credentials were connected. No paid resource was created.
- No release tag is created; the available GitHub connection does not expose a tag-creation action.

## Next steps

1. Review and publish the tested 1.1.0 source, UI, tests, and documentation with a non-force expected-head update.
2. Verify the 1.1.0 GitHub Actions matrix and fix any genuine failures without weakening tests.
3. Add a forecast-data adapter and backtesting only after an authoritative data owner, format, privacy boundary, and deployment target are established.
