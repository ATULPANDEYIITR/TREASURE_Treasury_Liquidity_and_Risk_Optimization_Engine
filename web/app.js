"use strict";

const DEFAULTS = Object.freeze({
  opening_cash: 45000000,
  minimum_cash_buffer: 25000000,
  daily_inflow: 980000,
  daily_outflow: 1000000,
  inflow_volatility: 0.18,
  outflow_volatility: 0.15,
  horizon_days: 90,
  simulations: 1800,
  stress_inflow_haircut: 0.25,
  stress_outflow_multiplier: 1.15,
  annual_opportunity_cost_rate: 0.025,
  annual_funding_cost_rate: 0.12,
  max_additional_buffer: 30000000,
  optimization_steps: 31,
  max_buffer_breach_probability: 0.05,
  max_insolvency_probability: 0.005,
  minimum_survival_days: 30,
  minimum_survival_probability: 0.95,
  seed: 42,
  currency: "INR"
});

const state = { analysis: null, optimization: null, backtest: null, running: false, backtesting: false, toastTimer: null };
const $ = (selector) => document.querySelector(selector);
const form = $("#assumptionsForm");

function money(value, currency = currentCurrency()) {
  if (!Number.isFinite(Number(value))) return "—";
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency", currency, maximumFractionDigits: 0,
      notation: Math.abs(Number(value)) >= 1e9 ? "compact" : "standard"
    }).format(Number(value));
  } catch (_) {
    return `${currency} ${Math.round(Number(value)).toLocaleString("en-IN")}`;
  }
}

function compactMoney(value, currency = currentCurrency()) {
  if (!Number.isFinite(Number(value))) return "—";
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency", currency, notation: "compact", maximumFractionDigits: 1
    }).format(Number(value));
  } catch (_) {
    return `${currency} ${Number(value).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
  }
}

function currentCurrency() {
  return form.elements.currency.value || DEFAULTS.currency;
}

function readAssumptions() {
  const payload = {};
  for (const [key, fallback] of Object.entries(DEFAULTS)) {
    const control = form.elements.namedItem(key);
    if (!control) continue;
    if (key === "currency") payload[key] = control.value;
    else if (Number.isInteger(fallback)) payload[key] = Number.parseInt(control.value, 10);
    else payload[key] = Number(control.value);
  }
  return payload;
}

function setLoading(loading) {
  state.running = loading;
  document.body.classList.toggle("is-loading", loading);
  $("#runButton").disabled = loading;
  $("#submitButton").disabled = loading;
  $("#runButton").innerHTML = loading ? '<span class="run-glyph">◌</span> Running model…' : '<span class="run-glyph">↗</span> Run analysis';
  $("#submitButton").innerHTML = loading ? '<span class="run-glyph">◌</span> Calculating…' : '<span class="run-glyph">↗</span> Calculate liquidity outlook';
  $("#modelStatus").textContent = loading ? "MODEL RUNNING" : "MODEL READY";
}

function showToast(message, isError = false) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.add("show");
  window.clearTimeout(state.toastTimer);
  state.toastTimer = window.setTimeout(() => toast.classList.remove("show"), 3600);
}

async function postJson(path, payload) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify(payload),
    credentials: "same-origin"
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const details = body.details && typeof body.details === "object"
      ? Object.entries(body.details).map(([key, value]) => `${key}: ${value}`).join(" · ")
      : body.message;
    throw new Error(details || `Request failed (${response.status}).`);
  }
  return body;
}

function percentage(value) {
  return `${(Number(value) * 100).toFixed(1)}%`;
}

function renderSnapshot(analysis) {
  const base = analysis.base;
  const stress = analysis.stress;
  const currency = analysis.currency;
  $("#p05Ending").textContent = compactMoney(base.ending_cash.p05, currency);
  $("#breachProbability").textContent = percentage(base.buffer_breach_probability);
  $("#tailShortfall").textContent = compactMoney(base.shortfall_p95, currency);
  $("#medianMinimum").textContent = compactMoney(base.minimum_cash.median, currency);
  const recovery = base.survival.recovery;
  const breachedPaths = recovery.paths_with_buffer_breach;
  if (breachedPaths === 0) {
    $("#recoveryProbability").textContent = "N/A";
    $("#recoveryProbabilityFoot").textContent = "No simulated paths breached the policy floor";
    $("#recoveryDuration").textContent = "—";
    $("#recoveryDurationFoot").textContent = "No post-breach recovery period was observed";
    $("#p95DaysBelowBuffer").textContent = "—";
    $("#p95ConsecutiveBreach").textContent = "—";
  } else {
    $("#recoveryProbability").textContent = percentage(recovery.recovery_probability_given_breach);
    $("#recoveryProbabilityFoot").textContent = `${recovery.paths_recovered_by_horizon.toLocaleString("en-IN")} of ${breachedPaths.toLocaleString("en-IN")} breached paths recovered by the horizon`;
    $("#recoveryDuration").textContent = recovery.median_days_to_recovery_after_first_breach === null
      ? "Not observed"
      : `${recovery.median_days_to_recovery_after_first_breach.toFixed(1)} days`;
    $("#recoveryDurationFoot").textContent = recovery.median_days_to_recovery_after_first_breach === null
      ? "No breached path returned to the policy floor"
      : "Median elapsed days from first breach to first recovery";
    $("#p95DaysBelowBuffer").textContent = `${recovery.p95_days_below_buffer_given_breach.toFixed(1)} days`;
    $("#p95ConsecutiveBreach").textContent = `${recovery.p95_max_consecutive_breach_days.toFixed(1)} days`;
  }
  $("#baseBreach").textContent = percentage(base.buffer_breach_probability);
  $("#stressBreach").textContent = percentage(stress.buffer_breach_probability);
  $("#stressShortfall").textContent = money(stress.expected_buffer_shortfall, currency);
  const delta = stress.buffer_breach_probability - base.buffer_breach_probability;
  let insight = "The stress case does not increase the modeled buffer-breach probability under these assumptions.";
  if (delta > 0.000001) {
    insight = `Stress conditions lift breach likelihood by ${(delta * 100).toFixed(1)} percentage points. Review funding access and contingency actions.`;
  }
  $("#scenarioInsight").textContent = insight;
  $("#horizonLabel").textContent = `${analysis.assumptions.horizon_days} days`;
  $("#simulationLabel").textContent = `${analysis.assumptions.simulations.toLocaleString("en-IN")} paths`;
  $("#modelTimestamp").textContent = `Seed ${analysis.assumptions.seed} · reproducible run`;
  renderLiquidityChart(base.daily_percentiles, analysis.assumptions.minimum_cash_buffer, currency);
  renderAdvancedRisk(analysis);
}

function renderLiquidityChart(points, buffer, currency) {
  const svg = $("#liquidityChart");
  const placeholder = $("#chartPlaceholder");
  if (!Array.isArray(points) || points.length === 0) return;
  const width = 1000;
  const height = 340;
  const pad = { left: 74, right: 24, top: 19, bottom: 34 };
  const allValues = points.flatMap((point) => [point.p05, point.p95, point.median]).concat([buffer]);
  let minValue = Math.min(...allValues);
  let maxValue = Math.max(...allValues);
  const spread = Math.max(maxValue - minValue, Math.abs(maxValue) * 0.06, 1);
  minValue -= spread * 0.12;
  maxValue += spread * 0.12;
  const x = (index) => pad.left + (index / Math.max(points.length - 1, 1)) * (width - pad.left - pad.right);
  const y = (value) => pad.top + ((maxValue - value) / (maxValue - minValue)) * (height - pad.top - pad.bottom);
  const upper = points.map((point, index) => `${x(index).toFixed(1)},${y(point.p95).toFixed(1)}`).join(" ");
  const lower = [...points].reverse().map((point, reverseIndex) => {
    const index = points.length - 1 - reverseIndex;
    return `${x(index).toFixed(1)},${y(point.p05).toFixed(1)}`;
  }).join(" ");
  const median = points.map((point, index) => `${index === 0 ? "M" : "L"}${x(index).toFixed(1)},${y(point.median).toFixed(1)}`).join(" ");
  const grid = Array.from({ length: 5 }, (_, index) => {
    const value = minValue + (maxValue - minValue) * index / 4;
    const yy = y(value);
    return `<line x1="${pad.left}" x2="${width - pad.right}" y1="${yy}" y2="${yy}" stroke="rgba(159,188,216,.12)" stroke-dasharray="3 6"/><text x="${pad.left - 12}" y="${yy + 4}" text-anchor="end" fill="#71879e" font-size="11" font-family="DM Mono,monospace">${escapeXml(compactMoney(value, currency))}</text>`;
  }).join("");
  const bufferY = y(buffer);
  const midX = (pad.left + width - pad.right) / 2;
  const xLabels = `<text x="${pad.left}" y="${height - 8}" fill="#71879e" font-size="10" font-family="DM Mono,monospace">1</text><text x="${midX}" y="${height - 8}" text-anchor="middle" fill="#71879e" font-size="10" font-family="DM Mono,monospace">${Math.ceil(points.length / 2)}</text><text x="${width - pad.right}" y="${height - 8}" text-anchor="end" fill="#71879e" font-size="10" font-family="DM Mono,monospace">${points.length}</text>`;
  svg.innerHTML = `${grid}<polygon points="${upper} ${lower}" fill="rgba(77,224,193,.13)" stroke="none"/><line x1="${pad.left}" x2="${width - pad.right}" y1="${bufferY}" y2="${bufferY}" stroke="#f5bb6b" stroke-width="1.4" stroke-dasharray="6 5"/><text x="${width - pad.right - 2}" y="${Math.max(bufferY - 7, 12)}" text-anchor="end" fill="#f5bb6b" font-size="10" font-family="DM Mono,monospace">POLICY FLOOR</text><path d="${median}" fill="none" stroke="#4de0c1" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>${xLabels}`;
  svg.hidden = false;
  placeholder.hidden = true;
}

function renderAdvancedRisk(analysis) {
  const controls = analysis.risk_controls;
  const reverse = analysis.reverse_stress;
  const badge = $("#policyStatus");
  badge.textContent = controls.status_label;
  badge.className = `policy-status ${controls.status}`;

  const checkMarkup = controls.checks.map((check) => {
    const passed = Boolean(check.passed);
    const observed = check.assessable === false ? "NOT ASSESSED" : percentage(check.observed);
    const limit = percentage(check.limit);
    return `<div class="policy-check ${passed ? "passed" : "failed"}">
      <span class="check-mark" aria-hidden="true">${passed ? "✓" : "!"}</span>
      <div class="check-copy"><strong>${escapeXml(check.label)}</strong><small>Observed ${observed} · Limit ${check.operator} ${limit}${check.reason ? ` · ${escapeXml(check.reason)}` : ""}</small></div>
      <span class="check-state">${passed ? "PASS" : "BREACH"}</span>
    </div>`;
  }).join("");
  $("#policyChecks").innerHTML = checkMarkup || '<div class="empty-inline">No policy checks returned.</div>';

  if (reverse.status === "threshold_found") {
    $("#reverseSeverity").textContent = `${Number(reverse.severity_multiplier).toFixed(2)}×`;
    $("#reverseDetails").textContent = `At the threshold: ${(reverse.inflow_haircut * 100).toFixed(1)}% inflow haircut, ${Number(reverse.outflow_multiplier).toFixed(2)}× outflows and ${(reverse.buffer_breach_probability * 100).toFixed(1)}% breach probability. Target: ${(reverse.target_probability * 100).toFixed(1)}%.`;
  } else if (reverse.status === "already_breached") {
    $("#reverseSeverity").textContent = "0.00×";
    $("#reverseDetails").textContent = `The base case already reaches the ${(reverse.target_probability * 100).toFixed(1)}% policy threshold.`;
  } else {
    $("#reverseSeverity").textContent = "Not reached";
    $("#reverseDetails").textContent = `Even at the search ceiling, breach probability is ${(reverse.buffer_breach_probability * 100).toFixed(1)}%, below the ${(reverse.target_probability * 100).toFixed(1)}% threshold.`;
  }

  const scenarioRows = analysis.scenarios.map((scenario) => {
    const isSevere = scenario.id === "severe_liquidity";
    return `<tr class="${isSevere ? "severe-row" : ""}">
      <td><strong>${escapeXml(scenario.name)}</strong><small>${escapeXml(scenario.description)}</small></td>
      <td>${(scenario.inflow_haircut * 100).toFixed(0)}%</td>
      <td>${Number(scenario.outflow_multiplier).toFixed(2)}×</td>
      <td class="${scenario.buffer_breach_probability > analysis.assumptions.max_buffer_breach_probability ? "risk-high" : "risk-low"}">${percentage(scenario.buffer_breach_probability)}</td>
      <td class="${scenario.delta_buffer_breach_probability > 0 ? "risk-high" : "risk-low"}">${scenario.delta_buffer_breach_probability > 0 ? "+" : ""}${(scenario.delta_buffer_breach_probability * 100).toFixed(1)} pp</td>
      <td>${percentage(scenario.insolvency_probability)}</td>
      <td>${compactMoney(scenario.ending_cash_p05, analysis.currency)}</td>
    </tr>`;
  }).join("");
  $("#scenarioRows").innerHTML = scenarioRows;

  const ladderRows = analysis.base.liquidity_ladder.map((point) => `<tr>
    <td>${point.day}d</td>
    <td>${compactMoney(point.p05, analysis.currency)}</td>
    <td>${compactMoney(point.median, analysis.currency)}</td>
    <td class="${point.buffer_breach_probability > analysis.assumptions.max_buffer_breach_probability ? "risk-high" : "risk-low"}">${percentage(point.buffer_breach_probability)}</td>
  </tr>`).join("");
  $("#ladderRows").innerHTML = ladderRows;
}

function renderOptimization(result) {
  const selected = result.selected;
  $("#recommendedBuffer").textContent = money(selected.additional_buffer, result.currency);
  $("#recommendedCost").textContent = money(selected.total_modeled_cost, result.currency);
  $("#recommendedBreach").textContent = percentage(selected.buffer_breach_probability);
  $("#optimizationNote").textContent = `Search evaluated ${result.frontier.length} reserve levels across ${result.simulation_count.toLocaleString("en-IN")} stressed paths. The result is limited to the configured reserve range.`;
  renderFrontier(result.frontier, result.currency);
}

function renderFrontier(points, currency) {
  const svg = $("#frontierChart");
  const placeholder = $("#frontierPlaceholder");
  const width = 700;
  const height = 250;
  const pad = { left: 62, right: 22, top: 18, bottom: 35 };
  const maxX = Math.max(...points.map((point) => point.additional_buffer), 1);
  const minY = Math.min(...points.map((point) => point.total_modeled_cost));
  const maxY = Math.max(...points.map((point) => point.total_modeled_cost));
  const rangeY = Math.max(maxY - minY, Math.abs(maxY) * 0.08, 1);
  const x = (value) => pad.left + value / maxX * (width - pad.left - pad.right);
  const y = (value) => pad.top + (maxY + rangeY * .12 - value) / (rangeY * 1.24) * (height - pad.top - pad.bottom);
  const line = points.map((point, index) => `${index ? "L" : "M"}${x(point.additional_buffer).toFixed(1)},${y(point.total_modeled_cost).toFixed(1)}`).join(" ");
  const best = points.reduce((current, point) => point.total_modeled_cost < current.total_modeled_cost ? point : current, points[0]);
  const bestX = x(best.additional_buffer);
  const bestY = y(best.total_modeled_cost);
  const grid = Array.from({ length: 4 }, (_, index) => {
    const value = minY + rangeY * index / 3;
    const yy = y(value);
    return `<line x1="${pad.left}" x2="${width - pad.right}" y1="${yy}" y2="${yy}" stroke="rgba(159,188,216,.12)" stroke-dasharray="3 6"/><text x="${pad.left - 10}" y="${yy + 4}" text-anchor="end" fill="#71879e" font-size="10" font-family="DM Mono,monospace">${escapeXml(compactMoney(value, currency))}</text>`;
  }).join("");
  svg.innerHTML = `${grid}<path d="${line}" fill="none" stroke="#78adff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><line x1="${bestX}" x2="${bestX}" y1="${bestY}" y2="${height - pad.bottom}" stroke="#4de0c1" stroke-dasharray="4 4" opacity=".65"/><circle cx="${bestX}" cy="${bestY}" r="5.5" fill="#4de0c1" stroke="#07111f" stroke-width="3"/><text x="${Math.min(bestX + 10, width - 145)}" y="${Math.max(bestY - 12, 12)}" fill="#4de0c1" font-size="10" font-family="DM Mono,monospace">SELECTED RESERVE</text><text x="${pad.left}" y="${height - 8}" fill="#71879e" font-size="10" font-family="DM Mono,monospace">0</text><text x="${width - pad.right}" y="${height - 8}" text-anchor="end" fill="#71879e" font-size="10" font-family="DM Mono,monospace">${escapeXml(compactMoney(maxX, currency))}</text>`;
  svg.hidden = false;
  placeholder.hidden = true;
}

function escapeXml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;"
  })[character]);
}

async function runAnalysis(event) {
  if (event) event.preventDefault();
  if (state.running) return;
  if (!form.reportValidity()) {
    showToast("Review the highlighted model inputs.", true);
    return;
  }
  const payload = readAssumptions();
  state.backtest = null;
  $("#templateButton").disabled = true;
  $("#backtestButton").disabled = true;
  $("#backtestExportButton").disabled = true;
  $("#backtestMetrics").innerHTML = ["MEAN ABSOLUTE ERROR", "ROOT MEAN SQUARED ERROR", "FORECAST BIAS", "90% INTERVAL COVERAGE", "P95 ABSOLUTE ERROR", "MAPE", "SMAPE", "MEDIAN PINBALL LOSS"].map((label) => `<div class="backtest-metric"><span>${label}</span><strong>—</strong></div>`).join("");
  $("#backtestRows").innerHTML = `<tr><td colspan="6" class="empty-cell">Run a backtest to populate daily exception details.</td></tr>`;
  $("#backtestStatus").textContent = "Forecast refreshed. Choose an actual cash CSV to validate this run.";
  setLoading(true);
  try {
    const analysis = await postJson("/api/simulate", payload);
    state.analysis = analysis;
    $("#templateButton").disabled = false;
    $("#backtestButton").disabled = !$("#backtestFile").files?.length;
    renderSnapshot(analysis);
    const optimization = await postJson("/api/optimize", payload);
    state.optimization = optimization;
    renderOptimization(optimization);
    showToast("Liquidity forecast and reserve frontier updated.");
  } catch (error) {
    showToast(error.message || "The model could not complete this request.", true);
  } finally {
    setLoading(false);
  }
}

function parseCsvRows(source) {
  const rows = [];
  let row = [];
  let cell = "";
  let quoted = false;
  const text = String(source).replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  for (let index = 0; index < text.length; index += 1) {
    const character = text[index];
    if (quoted) {
      if (character === '"' && text[index + 1] === '"') {
        cell += '"';
        index += 1;
      } else if (character === '"') {
        quoted = false;
      } else {
        cell += character;
      }
    } else if (character === '"') {
      if (cell.length > 0) throw new Error("CSV contains an unexpected quote in an unquoted field.");
      quoted = true;
    } else if (character === ",") {
      row.push(cell.trim());
      cell = "";
    } else if (character === "\n") {
      row.push(cell.trim());
      if (row.some((value) => value !== "")) rows.push(row);
      row = [];
      cell = "";
    } else {
      cell += character;
    }
  }
  if (quoted) throw new Error("CSV contains an unterminated quoted field.");
  row.push(cell.trim());
  if (row.some((value) => value !== "")) rows.push(row);
  return rows;
}

function renderBacktest(result) {
  state.backtest = result;
  const metrics = result.metrics;
  const badgeClass = result.status === "within_calibration_band" ? "passed" : result.status === "coverage_review" ? "failed" : "pending";
  const summary = [
    ["MEAN ABSOLUTE ERROR", money(metrics.mae, result.currency)],
    ["ROOT MEAN SQUARED ERROR", money(metrics.rmse, result.currency)],
    ["FORECAST BIAS", money(metrics.mean_error_forecast_minus_actual, result.currency)],
    ["90% INTERVAL COVERAGE", percentage(metrics.interval_90_coverage)],
    ["P95 ABSOLUTE ERROR", money(metrics.p95_absolute_error, result.currency)],
    ["MAPE", metrics.mape_percent === null ? "n/a" : `${metrics.mape_percent.toFixed(2)}%`],
    ["SMAPE", metrics.smape_percent === null ? "n/a" : `${metrics.smape_percent.toFixed(2)}%`],
    ["MEDIAN PINBALL LOSS", money(metrics.pinball_loss_p50, result.currency)]
  ];
  $("#backtestMetrics").innerHTML = summary.map(([label, value]) => `<div class="backtest-metric"><span>${escapeXml(label)}</span><strong>${escapeXml(value)}</strong></div>`).join("");
  const sourceLabel = result.forecast_source === "uploaded_historical_forecast" ? "ARCHIVED FORECAST" : "SEEDED MODEL DIAGNOSTIC";
  $("#backtestStatus").innerHTML = `<span class="backtest-badge ${badgeClass}">${escapeXml(result.status_label)}</span><span class="backtest-source">${sourceLabel}</span><span>${result.sample_size} observations · ${metrics.lower_exception_count} lower exceptions · ${metrics.upper_exception_count} upper exceptions · coverage gap ${metrics.coverage_gap_percentage_points > 0 ? "+" : ""}${metrics.coverage_gap_percentage_points.toFixed(2)} pp</span>`;
  $("#backtestInterpretation").textContent = result.interpretation;
  $("#backtestExportButton").disabled = false;
  $("#backtestRows").innerHTML = result.daily_results.map((item) => {
    const direction = item.exception_direction;
    const exceptionLabel = direction === "lower" ? "BELOW P05" : direction === "upper" ? "ABOVE P95" : "IN RANGE";
    const rowClass = direction ? `backtest-exception ${direction}` : "";
    return `<tr class="${rowClass}">
      <td>${item.day}</td>
      <td>${escapeXml(money(item.actual_cash, result.currency))}</td>
      <td>${escapeXml(money(item.forecast_median, result.currency))}</td>
      <td>${escapeXml(money(item.forecast_p05, result.currency))} – ${escapeXml(money(item.forecast_p95, result.currency))}</td>
      <td>${escapeXml(money(item.absolute_error, result.currency))}</td>
      <td>${exceptionLabel}</td>
    </tr>`;
  }).join("");
}

async function runBacktest() {
  if (state.backtesting) return;
  if (!state.analysis) {
    showToast("Run the liquidity forecast before backtesting actual cash.", true);
    return;
  }
  const file = $("#backtestFile").files?.[0];
  if (!file) {
    showToast("Choose a historical cash CSV file first.", true);
    return;
  }
  if (file.size > 65_536) {
    showToast("CSV file exceeds the 64 KiB upload limit.", true);
    return;
  }

  const button = $("#backtestButton");
  const status = $("#backtestStatus");
  state.backtesting = true;
  button.disabled = true;
  button.textContent = "Validating actuals…";
  status.textContent = "Reading and validating daily observations…";
  try {
    const rows = parseCsvRows(await file.text());
    if (rows.length < 2) throw new Error("CSV must contain a header and at least one data row.");
    const header = rows[0].map((value) => value.toLowerCase());
    const dayIndex = header.indexOf("day");
    const actualIndex = header.indexOf("actual_cash");
    const forecastColumns = ["forecast_p05", "forecast_median", "forecast_p95"];
    const forecastIndexes = forecastColumns.map((name) => header.indexOf(name));
    const currencyIndex = header.indexOf("currency");
    const suppliedForecast = forecastIndexes.every((index) => index >= 0);
    const partialForecast = forecastIndexes.some((index) => index >= 0) && !suppliedForecast;
    if (dayIndex < 0 || actualIndex < 0) throw new Error("CSV header must contain day and actual_cash columns.");
    if (partialForecast) throw new Error("For archived forecast backtesting, include all three columns: forecast_p05, forecast_median and forecast_p95.");
    if (suppliedForecast && currencyIndex < 0) throw new Error("Archived forecast templates must include the currency column.");
    const expectedDays = state.analysis.assumptions.horizon_days;
    const observations = rows.slice(1);
    if (observations.length !== expectedDays) {
      throw new Error(`Expected exactly ${expectedDays} daily rows for this forecast; received ${observations.length}.`);
    }
    const actualCash = observations.map((row, index) => {
      const dayText = row[dayIndex];
      const actualText = row[actualIndex];
      const day = Number(dayText);
      const value = Number(actualText);
      if (dayText === "" || !Number.isInteger(day) || day !== index + 1) {
        throw new Error(`Day column must be sequential from 1. Row ${index + 2} should contain day ${index + 1}.`);
      }
      if (actualText === "" || !Number.isFinite(value)) {
        throw new Error(`actual_cash on day ${index + 1} must be a finite number.`);
      }
      if (currencyIndex >= 0 && row[currencyIndex] !== state.analysis.currency) {
        throw new Error(`Currency on day ${index + 1} must match the active forecast currency (${state.analysis.currency}).`);
      }
      if (Math.abs(value) > 1_000_000_000_000) {
        throw new Error(`actual_cash on day ${index + 1} exceeds the supported monetary range.`);
      }
      return value;
    });
    const forecastPoints = suppliedForecast ? observations.map((row, index) => {
      const point = { day: index + 1 };
      for (const [key, columnIndex] of [["p05", forecastIndexes[0]], ["median", forecastIndexes[1]], ["p95", forecastIndexes[2]]]) {
        const cell = row[columnIndex];
        const value = Number(cell);
        if (cell === "" || !Number.isFinite(value) || Math.abs(value) > 1_000_000_000_000) {
          throw new Error(`${forecastColumns[forecastIndexes.indexOf(columnIndex)]} on day ${index + 1} must be a finite supported number.`);
        }
        point[key] = value;
      }
      if (!(point.p05 <= point.median && point.median <= point.p95)) {
        throw new Error(`Forecast percentiles must satisfy P05 ≤ median ≤ P95 on day ${index + 1}.`);
      }
      return point;
    }) : null;
    button.textContent = "Running backtest…";
    status.textContent = suppliedForecast
      ? "Comparing realized cash with the archived forecast percentiles…"
      : "Recreating the seeded forecast for a model calibration diagnostic…";
    const result = await postJson("/api/backtest", {
      ...state.analysis.assumptions,
      actual_cash: actualCash,
      ...(forecastPoints ? { forecast_points: forecastPoints } : {})
    });
    renderBacktest(result);
    showToast("Historical forecast backtest completed.");
  } catch (error) {
    status.textContent = error.message || "Backtesting could not be completed.";
    showToast(error.message || "Backtesting could not be completed.", true);
  } finally {
    state.backtesting = false;
    button.disabled = !state.analysis || !$("#backtestFile").files?.length;
    button.textContent = "Run backtest";
  }
}

function exportBacktestReport() {
  if (!state.backtest) {
    showToast("Run a backtest before exporting its report.", true);
    return;
  }
  const result = state.backtest;
  const metricRows = Object.entries(result.metrics).map(([name, value]) => ["metric", name, value ?? "", result.currency]);
  const rows = [["record_type", "day", "actual_cash", "forecast_p05", "forecast_median", "forecast_p95", "absolute_error", "within_90_percent_interval", "exception_direction", "currency"]];
  rows.push(...metricRows.map(([type, name, value, currency]) => [type, name, value, "", "", "", "", "", "", currency]));
  for (const item of result.daily_results) {
    rows.push(["daily_backtest", item.day, item.actual_cash, item.forecast_p05, item.forecast_median, item.forecast_p95, item.absolute_error, item.within_90_percent_interval, item.exception_direction || "", result.currency]);
  }
  const csv = rows.map((row) => row.map((value) => {
    const text = String(value);
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  }).join(",")).join("\n");
  const blob = new Blob([`\uFEFF${csv}`], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `treasure-backtest-report-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  showToast("Backtest metrics and daily exception report exported.");
}

function exportBacktestTemplate() {
  if (!state.analysis) {
    showToast("Run the liquidity forecast before exporting a backtest template.", true);
    return;
  }
  const rows = [["day", "actual_cash", "forecast_p05", "forecast_median", "forecast_p95", "currency"]];
  for (const point of state.analysis.base.daily_percentiles) {
    rows.push([point.day, "", point.p05, point.median, point.p95, state.analysis.currency]);
  }
  const csv = rows.map((row) => row.join(",")).join("\n");
  const blob = new Blob([`\uFEFF${csv}`], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `treasure-backtest-template-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  showToast("Forecast template exported. Fill actual_cash and upload it to run a historical backtest.");
}

function exportCsv() {
  if (!state.analysis) {
    showToast("Run the model before exporting a forecast.", true);
    return;
  }
  const currency = state.analysis.currency;
  const rows = [["record_type", "day", "scenario", "p05_cash", "median_cash", "p95_cash", "minimum_cash_buffer", "buffer_breach_probability", "buffer_breach_delta_vs_base", "insolvency_probability", "currency"]];
  for (const point of state.analysis.base.daily_percentiles) {
    rows.push(["daily_forecast", point.day, "base", point.p05, point.median, point.p95, state.analysis.assumptions.minimum_cash_buffer, "", "", "", currency]);
  }
  for (const point of state.analysis.base.liquidity_ladder) {
    rows.push(["liquidity_ladder", point.day, "base", point.p05, point.median, point.p95, state.analysis.assumptions.minimum_cash_buffer, point.buffer_breach_probability, "", "", currency]);
  }
  for (const scenario of state.analysis.scenarios) {
    rows.push(["scenario", "", scenario.name, scenario.ending_cash_p05, scenario.ending_cash_median, "", state.analysis.assumptions.minimum_cash_buffer, scenario.buffer_breach_probability, scenario.delta_buffer_breach_probability, scenario.insolvency_probability, currency]);
  }
  const csv = rows.map((row) => row.map((value) => {
    const text = String(value);
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  }).join(",")).join("\n");
  const blob = new Blob([`\uFEFF${csv}`], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `treasure-advanced-liquidity-risk-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  showToast("Advanced liquidity risk report exported.");
}

function syncControlStrip() {
  const horizon = Number(form.elements.horizon_days.value);
  const simulations = Number(form.elements.simulations.value);
  $("#horizonLabel").textContent = `${horizon || 0} days`;
  $("#simulationLabel").textContent = `${(simulations || 0).toLocaleString("en-IN")} paths`;
}

form.addEventListener("submit", runAnalysis);
$("#runButton").addEventListener("click", runAnalysis);
$("#exportButton").addEventListener("click", exportCsv);
$("#backtestButton").addEventListener("click", runBacktest);
$("#templateButton").addEventListener("click", exportBacktestTemplate);
$("#backtestExportButton").addEventListener("click", exportBacktestReport);
$("#backtestFile").addEventListener("change", () => {
  $("#backtestButton").disabled = !state.analysis || !$("#backtestFile").files?.length;
  if ($("#backtestFile").files?.length) {
    $("#backtestStatus").textContent = `Selected ${$("#backtestFile").files[0].name}. Run the backtest to compare realized cash with archived forecast percentiles when supplied.`;
  }
});
form.addEventListener("input", (event) => {
  if (event.target.name === "horizon_days" || event.target.name === "simulations") syncControlStrip();
});

syncControlStrip();
runAnalysis();
