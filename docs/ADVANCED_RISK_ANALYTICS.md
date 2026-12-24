# Advanced risk analytics

TREASURE 1.1.0 adds decision-support views on top of its base Monte Carlo liquidity forecast. The additional metrics are deterministic for a fixed assumptions payload and seed.

## Scenario library

The scenario matrix contains four profiles:

| Scenario | Inflow haircut | Outflow multiplier | Flow volatility | Purpose |
|---|---:|---:|---:|---|
| Policy stress | User configured | User configured | Base CV | Organization-defined baseline sensitivity |
| Severe liquidity squeeze | At least 40% | At least 1.30x | 1.20x inflow / 1.30x outflow CV | Broad adverse liquidity conditions |
| Inflow disruption | At least 55% | At least 1.10x | 1.40x inflow / 1.10x outflow CV | Collection delays or receipts disruption |
| Outflow spike | At least 15% | At least 1.50x | 1.10x inflow / 1.50x outflow CV | Payment acceleration or exceptional outflows |

The policy-scenario values are floors: a more severe user-configured policy shock is retained. All scenarios use a common seeded random stream. Scenario results are not assigned likelihood weights and must not be interpreted as probability-weighted forecasts.

## Survival and liquidity ladder

Each path stores the first day its cash balance falls below the minimum cash buffer and the first day it falls below zero. If a path does not breach during the forecast, its first-breach day is right-censored at `horizon_days + 1`. The API returns:

- Median and 95th-percentile days to buffer breach, including the censor marker.
- Probability of no buffer breach by the forecast horizon.
- Cash P05, median, P95, and cumulative buffer-breach probability at standard day buckets.

The ladder is clipped to the configured horizon. It does not interpolate values beyond the forecast horizon.

## Policy guardrails

The severe-liquidity scenario is evaluated against four user assumptions: maximum buffer-breach probability, maximum insolvency probability, minimum survival days, and minimum survival probability. Three comparisons are currently active; the minimum-survival-days setting defines the time point for the survival-probability check.

A requested survival day beyond the forecast horizon is **not assessable** and fails closed. This avoids reporting an incomplete horizon as a successful control. The returned control status is one of:

- `within_limits`: every control was assessed and passed.
- `attention`: exactly one control failed or could not be assessed.
- `action_required`: two or more controls failed or could not be assessed.

These are application guardrails. They are not automatically regulatory metrics or approved corporate limits.

## Reverse stress

The reverse-stress engine searches for the smallest severity multiplier at which buffer-breach probability reaches the configured maximum. It holds volatility and the random path sequence constant while scaling the inflow haircut and outflow multiplier. This construction preserves pathwise non-increasing cash as severity increases, which makes bounded bisection defensible.

The search runs from zero to a severity multiplier of four. It returns:

- `threshold_found`: an approximate threshold and the associated haircut/multiplier.
- `already_breached`: the unshocked base case already exceeds the threshold.
- `not_reached`: the threshold was not reached within the configured search ceiling.

The result is approximate because the simulation probability is discrete in increments of `1 / simulations` and bisection is bounded. It is not a full reverse-stress governance process or a claim that the shock is likely.

## Reporting

The dashboard's CSV export uses a rectangular record schema with `record_type` values for:

- `daily_forecast`: daily base-case cash percentiles.
- `liquidity_ladder`: time-bucket cash percentiles and cumulative breach probability.
- `scenario`: scenario ending cash P05/median, breach probability, and insolvency probability.

## Interpretation safeguards

- All monetary amounts in a run use one currency; currency selection formats values and does not convert them.
- Scenario assumptions are transparent sensitivity inputs; no empirical calibration is claimed.
- Do not use the model as LCR/NSFR, a regulatory return, a bank statement reconciliation, or an ALM engine.
- Backtest forecasts against actual cash flows and independently validate the distribution, dependencies, limits, funding treatment, and event calendars before production use.
