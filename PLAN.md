# TREASURE delivery plan

## Definition of done

- [x] Preserve the original project state before implementation.
- [x] Build a validated, bounded treasury assumption model.
- [x] Implement deterministic Monte Carlo base and stress cash-flow simulations.
- [x] Calculate liquidity percentiles, buffer breach, insolvency, and shortfall measures.
- [x] Implement a stress-based incremental cash-buffer cost frontier.
- [x] Deliver a responsive, accessible browser dashboard with CSV export.
- [x] Expose health, simulation, and optimization JSON endpoints.
- [x] Add unit and local HTTP integration tests.
- [x] Add CI for supported Python versions.
- [x] Add container build and runtime health check.
- [x] Document setup, API, architecture, model assumptions, limitations, and security boundaries.
- [x] Add multi-scenario liquidity stress library with common random numbers.
- [x] Add first-breach timing, survival analysis, and time-bucket liquidity ladder.
- [x] Add configurable liquidity policy guardrails and reverse stress testing.
- [x] Add advanced scenario/control dashboard and extended CSV reporting.
- [ ] Verify GitHub Actions after the advanced-risk release.
- [ ] Perform a fresh clone-based README verification (blocked by the execution environment's outbound DNS/network access).
- [ ] Configure a managed deployment only when an approved platform and credentials exist.

## Prioritized milestones

### P0 — Safe baseline and scope
Preserve the baseline and confirm repository state. Keep the system focused on treasury liquidity projection and reserve sizing.

### P1 — Core engine
Implement validation, reproducible Monte Carlo paths, base/stress measures, and reserve-cost grid search. Add tests before publishing.

### P2 — Product experience
Deliver the same-origin dashboard, responsive charts, editable assumptions, scenario comparison, and export.

### P3 — Delivery hardening
Add request boundaries, security headers, CI, container packaging, operational documentation, and troubleshooting guidance.

### P4 — External verification
Verify a fresh checkout, hosted CI, and managed deployment where credentials and a safe deployment target are available.


### P5 — Advanced liquidity risk intelligence (1.1.0)

Deliver multi-scenario stress coverage, path-level breach timing, survival controls, reverse stress calibration, and a decision-oriented dashboard. Keep assumptions explicit, fail closed on unassessable policy checks, and verify outputs with deterministic tests.
