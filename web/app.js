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

const state = { analysis: null, optimization: null, running: false, toastTimer: null };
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
  setLoading(true);
  try {
    const analysis = await postJson("/api/simulate", payload);
    state.analysis = analysis;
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
form.addEventListener("input", (event) => {
  if (event.target.name === "horizon_days" || event.target.name === "simulations") syncControlStrip();
});

syncControlStrip();
runAnalysis();
