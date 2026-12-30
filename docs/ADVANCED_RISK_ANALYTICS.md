# Advanced risk analytics

TREASURE 1.3.0 adds decision-support views on top of its base Monte Carlo liquidity forecast. The additional metrics are deterministic for a fixed assumptions payload and seed.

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

## Buffer recovery and breach duration (1.3.0)

The engine tracks each path's total number of days below the configured minimum cash buffer, its longest uninterrupted below-buffer spell, and the first later day that returns to or above the buffer after the first breach. A recovery on the day immediately after the first breach has an elapsed recovery delay of one day. A path that breaches and does not recover before the forecast ends is right-censored for recovery time; it is not assigned an artificial recovery duration.

The `survival.recovery` object contains:

| Field | Definition |
|---|---|
| `paths_with_buffer_breach` | Number of simulated paths that crossed below the minimum cash buffer at least once. |
| `paths_recovered_by_horizon` | Breached paths that returned to or above the buffer at least once after the first breach. |
| `recovery_probability_given_breach` | Recovered paths divided by breached paths; `null` when no path breached. |
| `median_days_to_recovery_after_first_breach` | Median elapsed days from first breach to first recovery, among paths that recovered; `null` when none recovered. |
| `p95_days_below_buffer_given_breach` | 95th percentile of total below-buffer days among breached paths. |
| `p95_max_consecutive_breach_days` | 95th percentile of each breached path's longest consecutive below-buffer spell. |

The recovery probability is conditional on breach, not an unconditional liquidity-survival probability. The first-recovery measure does not require the path to remain above the floor afterward. Total below-buffer days continue to count any later re-breaches. If no path breaches, the conditional duration and probability fields are `null`, not zero. Treat these outputs as model diagnostics and validate flow assumptions and recovery mechanics before operational use.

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


## Historical forecast backtesting (1.2.0)

The backtesting API compares one realized closing-cash observation per forecast day against a daily forecast distribution. For a proper historical backtest, retain the P05/median/P95 forecast produced by the dashboard, export the forecast template, fill the `actual_cash` column after the corresponding days have elapsed, and upload the completed file. This preserves the forecast as it was issued rather than regenerating it after outcomes are known.

The archived file schema is:

```csv
day,actual_cash,forecast_p05,forecast_median,forecast_p95,currency
1,44000000,43000000,44000000,45000000,INR
2,43800000,42900000,43900000,44900000,INR
```

Rows must be sequential, complete for the selected horizon, finite, within supported monetary limits, and expressed in the same currency and reporting perimeter. Values are raw numeric amounts without currency symbols or thousands separators; the CSV currency column must match the active model currency. Each row must satisfy `forecast_p05 <= forecast_median <= forecast_p95`. The API also accepts a `day,actual_cash`-only file; in that case it creates a fresh seeded forecast and labels the output as a model calibration diagnostic, not an archived forecast backtest.

Metrics include mean absolute error (MAE), root mean squared error (RMSE), mean forecast-minus-actual bias, MAPE and sMAPE where denominators are defined, the 95th percentile absolute error, empirical 90% interval coverage, coverage gap, lower/upper exception counts and rates, and P05/P50/P95 pinball loss. Fewer than 30 observations are labeled insufficient sample. The 85%-95% interval coverage band is a simple review heuristic, not a formal statistical acceptance test.

Backtesting data is held in memory for the request and is not written to disk. It is not a complete time-series rolling-origin validation framework, a regulatory traffic-light backtest, or proof of forecast stability. Use multiple forecast vintages and regimes before using the results for model governance.
