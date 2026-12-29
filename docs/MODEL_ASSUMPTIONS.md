# Model assumptions and limitations

## Daily cash flow

Each day draws a non-negative inflow and outflow from a mean-preserving lognormal distribution. The supplied daily values are arithmetic means. The `inflow_volatility` and `outflow_volatility` fields are coefficients of variation, not percentage-point standard deviations.

A shared standard-normal systemic shock is mixed with independent residual shocks. A positive systemic shock reduces inflows and increases outflows. The model uses fixed loadings of -0.25 for inflows and +0.35 for outflows. This represents a simple adverse co-movement assumption, not an empirically calibrated correlation matrix.

The stress case reduces mean inflows by `stress_inflow_haircut` and multiplies mean outflows by `stress_outflow_multiplier`. Paired random streams are used for base/stress comparison.

## Risk measures

- **Ending cash percentiles:** distribution of cash after the final forecast day.
- **Minimum cash:** lowest simulated end-of-day cash balance on each path.
- **Buffer breach probability:** fraction of paths whose minimum cash is below the configured minimum cash buffer.
- **Insolvency probability:** fraction of paths whose minimum cash is below zero.
- **Expected buffer shortfall:** average positive gap between the policy buffer and each path's minimum cash.
- **95th-percentile shortfall:** 95th percentile of the path-level positive buffer gap.
- **Conditional tail shortfall 95:** average of the worst 5% of path-level positive buffer gaps.
- **First buffer-breach day:** first simulated end-of-day balance below the configured floor; paths that never breach are right-censored at `horizon_days + 1`.
- **Survival probability:** fraction of paths that have not crossed the cash buffer by a selected day.
- **Liquidity ladder:** daily cash P05/median/P95 and cumulative buffer-breach probability at standard day buckets, clipped to the forecast horizon.

## Scenario analytics and policy controls

The scenario library contains the configured policy stress, severe liquidity squeeze, inflow disruption, and outflow spike. All use the same seeded random stream, which reduces sampling noise in comparisons. Scenario profiles are illustrative sensitivity cases, not empirical estimates of crisis likelihood.

The policy monitor evaluates the severe-liquidity scenario against the configured maximum buffer-breach probability, maximum insolvency probability, and minimum survival probability through the required survival day. If the forecast horizon does not cover the required survival day, the control is marked not assessable and fails closed. The thresholds are application inputs; they become organizational limits only after formal approval and independent validation.

The reverse-stress calculation holds volatility and random shocks constant and increases the inflow haircut and outflow multiplier together. Bisection searches for the smallest multiplier at which the simulated buffer-breach probability reaches the configured limit. Since only the mean inflow reduction and mean outflow increase change with severity, each simulated cash path is non-increasing with severity, supporting the monotonic threshold search. The search is bounded and approximate; the inflow haircut is capped at 100%, the outflow multiplier at 5.0x, and a result outside the severity ceiling is reported as not reached.

## Reserve search

The optimizer samples a linear grid from zero to `max_additional_buffer`. It adds each candidate to every stressed path's minimum cash, then estimates expected gap and the worst-5% average gap. Candidate cost is horizon-scaled reserve carry cost plus horizon-scaled expected funding cost. The selected result is the minimum-cost candidate on this finite grid, not a continuous global optimum.

## Important exclusions

The model does not include calibrated scenario probabilities, historical backtesting, statistical confidence intervals, intraday settlement timing, payment cutoffs, public holidays, weekly/seasonal patterns, forecast error calibration, account-level netting, concentration limits, legal-entity transfer restrictions, trapped cash, FX conversion, collateral haircuts, committed facilities, counterparty credit limits, derivatives, margin calls, taxes, interest compounding, debt amortization, or nonlinear funding curves. It assumes all monetary inputs are in one currency and that cash is fungible across the modeled perimeter.

The model is not a regulatory liquidity metric (including LCR/NSFR), audited forecast, ALM model, bank statement reconciliation, or replacement for treasury policy. Use approved data, backtesting, independent validation, and expert review before operational use.
