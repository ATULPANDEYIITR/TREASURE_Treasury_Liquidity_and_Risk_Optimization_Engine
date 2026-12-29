/* Progressive dashboard interactions. Core analysis remains in app.js. */
(() => {
  "use strict";
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const form = $("#assumptionsForm");
  const dialog = $("#commandDialog");
  const search = $("#commandSearch");
  const resultList = $("#commandResults");
  const emptyMessage = $("#commandEmpty");
  const densityButton = $("#densityButton");
  const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  const storageKey = "treasure.dashboard.compact-view";
  let activeTrigger = null;
  let currentAnalysis = null;

  const rangeDefinitions = [
    { name: "horizon_days", label: "Forecast horizon", format: value => Math.round(value) + " days" },
    { name: "simulations", label: "Monte Carlo paths", format: value => Math.round(value).toLocaleString("en-IN") + " paths" },
    { name: "stress_inflow_haircut", label: "Stress inflow haircut", format: value => (value * 100).toFixed(0) + "%" },
    { name: "stress_outflow_multiplier", label: "Stress outflow multiplier", format: value => Number(value).toFixed(2) + "×" }
  ];

  function installRangeControls() {
    if (!form) return;
    for (const definition of rangeDefinitions) {
      const numberInput = form.elements.namedItem(definition.name);
      if (!(numberInput instanceof HTMLInputElement)) continue;
      const field = numberInput.closest(".field");
      if (!field || field.querySelector(".range-control")) continue;
      const wrapper = document.createElement("div");
      wrapper.className = "range-control";
      const header = document.createElement("div");
      header.className = "range-control-header";
      const caption = document.createElement("span");
      caption.textContent = "QUICK ADJUST";
      const output = document.createElement("output");
      output.className = "range-value";
      output.htmlFor = "range-" + definition.name;
      header.append(caption, output);
      const slider = document.createElement("input");
      slider.type = "range";
      slider.className = "experience-slider";
      slider.id = "range-" + definition.name;
      slider.min = numberInput.min || "0";
      slider.max = numberInput.max || "100";
      slider.step = numberInput.step || "1";
      slider.value = numberInput.value;
      slider.setAttribute("aria-label", "Adjust " + definition.label.toLowerCase());
      wrapper.append(header, slider);
      field.append(wrapper);
      field.classList.add("has-quick-range");

      const refresh = value => {
        const numeric = Number(value);
        output.textContent = Number.isFinite(numeric) ? definition.format(numeric) : "—";
        slider.setAttribute("aria-valuetext", output.textContent);
      };
      slider.addEventListener("input", () => {
        numberInput.value = slider.value;
        numberInput.dispatchEvent(new Event("input", { bubbles: true }));
        refresh(slider.value);
      });
      numberInput.addEventListener("input", () => {
        const numeric = Number(numberInput.value);
        if (Number.isFinite(numeric)) {
          slider.value = String(numeric);
          refresh(numeric);
        } else {
          output.textContent = "—";
        }
      });
      refresh(numberInput.value);
    }
  }

  function setCompact(enabled) {
    document.body.classList.toggle("compact-view", enabled);
    if (densityButton) {
      densityButton.setAttribute("aria-pressed", String(enabled));
      densityButton.textContent = enabled ? "Comfortable view" : "Compact view";
      densityButton.title = enabled ? "Restore comfortable dashboard spacing" : "Switch to compact dashboard spacing";
    }
    try {
      window.localStorage.setItem(storageKey, enabled ? "true" : "false");
    } catch (_) {
      // Storage restrictions should not prevent normal dashboard use.
    }
  }

  function initializeDensity() {
    let enabled = false;
    try { enabled = window.localStorage.getItem(storageKey) === "true"; } catch (_) {}
    setCompact(enabled);
    densityButton?.addEventListener("click", () => {
      setCompact(!document.body.classList.contains("compact-view"));
    });
  }

  function visibleCommands() {
    return $$(".command-item:not([hidden])", resultList || document);
  }

  function filterCommands(query) {
    if (!resultList) return;
    const term = String(query || "").trim().toLowerCase();
    let count = 0;
    $$(".command-item", resultList).forEach(item => {
      item.hidden = !item.textContent.toLowerCase().includes(term);
      if (!item.hidden) count += 1;
    });
    if (emptyMessage) emptyMessage.hidden = count > 0;
  }

  function openPalette(trigger) {
    if (!dialog) return;
    activeTrigger = trigger || document.activeElement;
    if (typeof dialog.showModal === "function") {
      if (!dialog.open) dialog.showModal();
    } else {
      dialog.setAttribute("open", "");
    }
    if (search) {
      search.value = "";
      filterCommands("");
      search.focus();
    }
  }

  function closePalette() {
    if (!dialog) return;
    if (typeof dialog.close === "function" && dialog.open) dialog.close();
    else {
      dialog.removeAttribute("open");
      activeTrigger?.focus?.();
    }
  }

  function activateCommand(button) {
    const action = button.dataset.command;
    closePalette();
    if (action === "navigate") {
      const target = document.querySelector(button.dataset.target || "");
      target?.scrollIntoView({ behavior: reducedMotion ? "auto" : "smooth", block: "start" });
    } else if (action === "run") {
      $("#runButton")?.click();
    } else if (action === "export") {
      $("#exportButton")?.click();
    } else if (action === "density") {
      setCompact(!document.body.classList.contains("compact-view"));
    }
  }

  function initializePalette() {
    [$("#headerCommandButton"), $("#paletteButton")].filter(Boolean).forEach(button => {
      button.addEventListener("click", () => openPalette(button));
    });
    $("#commandClose")?.addEventListener("click", closePalette);
    search?.addEventListener("input", () => filterCommands(search.value));
    resultList?.addEventListener("click", event => {
      const button = event.target instanceof Element ? event.target.closest(".command-item") : null;
      if (button && !button.hidden) activateCommand(button);
    });
    resultList?.addEventListener("keydown", event => {
      const items = visibleCommands();
      if (!items.length) return;
      const current = items.indexOf(document.activeElement);
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const offset = event.key === "ArrowDown" ? 1 : -1;
        items[(current + offset + items.length) % items.length].focus();
      } else if (event.key === "Enter" && document.activeElement?.classList.contains("command-item")) {
        event.preventDefault();
        activateCommand(document.activeElement);
      }
    });
    dialog?.addEventListener("click", event => {
      if (event.target === dialog) closePalette();
    });
    dialog?.addEventListener("close", () => activeTrigger?.focus?.());
    document.addEventListener("keydown", event => {
      const target = event.target;
      const editing = target instanceof HTMLElement && (
        target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)
      );
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        openPalette($("#headerCommandButton"));
      } else if (event.key === "/" && !editing && !dialog?.open) {
        event.preventDefault();
        openPalette($("#paletteButton"));
      }
    });
  }

  function money(value, currency) {
    const numeric = Number(value);
    if (!Number.isFinite(numeric)) return "—";
    try {
      return new Intl.NumberFormat("en-IN", {
        style: "currency", currency, notation: "compact", maximumFractionDigits: 0
      }).format(numeric);
    } catch (_) {
      return currency + " " + Math.round(numeric).toLocaleString("en-IN");
    }
  }

  function inspectScenario(id) {
    if (!currentAnalysis || !id) return;
    const scenario = currentAnalysis.scenarios.find(item => item.id === id);
    if (!scenario) return;
    $$("#scenarioRows tr[data-scenario-id]").forEach(row => {
      const selected = row.dataset.scenarioId === id;
      row.classList.toggle("is-selected", selected);
      row.setAttribute("aria-selected", String(selected));
    });
    const panel = $("#scenarioDetail");
    if (!panel) return;
    panel.replaceChildren();
    const title = document.createElement("strong");
    title.textContent = scenario.name;
    const description = document.createElement("span");
    description.textContent = scenario.description;
    const values = [
      ["Inflow cut", (scenario.inflow_haircut * 100).toFixed(0) + "%"],
      ["Outflow factor", Number(scenario.outflow_multiplier).toFixed(2) + "×"],
      ["Breach probability", (scenario.buffer_breach_probability * 100).toFixed(2) + "%"],
      ["Insolvency", (scenario.insolvency_probability * 100).toFixed(2) + "%"],
      ["P05 ending cash", money(scenario.ending_cash_p05, currentAnalysis.currency)]
    ];
    const fragment = document.createDocumentFragment();
    fragment.append(title, description);
    values.forEach(([label, value]) => {
      const badge = document.createElement("span");
      badge.className = "detail-pill";
      badge.textContent = label + ": " + value;
      fragment.append(badge);
    });
    panel.append(fragment);
  }

  function initializeScenarioInspector() {
    const body = $("#scenarioRows");
    if (!body) return;
    body.addEventListener("click", event => {
      const row = event.target instanceof Element ? event.target.closest("tr[data-scenario-id]") : null;
      if (row) inspectScenario(row.dataset.scenarioId);
    });
    body.addEventListener("keydown", event => {
      const row = event.target instanceof Element ? event.target.closest("tr[data-scenario-id]") : null;
      if (row && (event.key === "Enter" || event.key === " ")) {
        event.preventDefault();
        inspectScenario(row.dataset.scenarioId);
      }
    });
  }

  function initializeSectionTracking() {
    if (!("IntersectionObserver" in window)) return;
    const sections = ["overview", "risk-intelligence", "backtesting", "assumptions", "optimization"]
      .map(id => document.getElementById(id)).filter(Boolean);
    const observer = new IntersectionObserver(entries => {
      const visible = entries.filter(entry => entry.isIntersecting)
        .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
      if (!visible) return;
      const id = visible.target.id;
      $$("[data-section-link]").forEach(link => {
        const active = link.dataset.sectionLink === id;
        link.classList.toggle("is-current", active);
        if (active) link.setAttribute("aria-current", "location");
        else link.removeAttribute("aria-current");
      });
      $$(".topnav .nav-link").forEach(link => {
        const active = link.getAttribute("href") === "#" + id;
        link.classList.toggle("active", active);
        if (active) link.setAttribute("aria-current", "location");
        else link.removeAttribute("aria-current");
      });
    }, { rootMargin: "-18% 0px -68% 0px", threshold: [0, .1, .25, .5] });
    sections.forEach(section => observer.observe(section));
  }

  async function readApiReadiness() {
    const indicator = $("#apiStatus");
    if (!indicator) return;
    try {
      const response = await fetch("/api/health/ready", {
        method: "GET", cache: "no-store", credentials: "same-origin",
        headers: { "Accept": "application/json" }
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok || result.status !== "ready") throw new Error("Readiness check failed");
      indicator.dataset.state = "ready";
      indicator.querySelector("span").textContent = "API READY";
      indicator.setAttribute("aria-label", "API ready. Dashboard assets are available.");
    } catch (_) {
      indicator.dataset.state = "error";
      indicator.querySelector("span").textContent = "API OFFLINE";
      indicator.setAttribute("aria-label", "API unavailable. Start or reconnect the local TREASURE server.");
    }
  }

  function initializeAnalysisEvents() {
    document.addEventListener("treasure:analysis-rendered", event => {
      currentAnalysis = event.detail?.analysis || null;
      if (!currentAnalysis) return;
      const timestamp = new Intl.DateTimeFormat("en-IN", {
        dateStyle: "medium", timeStyle: "short"
      }).format(new Date());
      const freshness = $("#runFreshness");
      if (freshness) freshness.textContent = "Updated " + timestamp;
      const modelTime = $("#modelTimestamp");
      if (modelTime) modelTime.textContent = "Last run " + timestamp + " · seed " + currentAnalysis.assumptions.seed;
      const severe = currentAnalysis.scenarios.find(item => item.id === "severe_liquidity");
      const first = severe || currentAnalysis.scenarios[0];
      if (first) inspectScenario(first.id);
    });
  }

  installRangeControls();
  initializeDensity();
  initializePalette();
  initializeScenarioInspector();
  initializeSectionTracking();
  initializeAnalysisEvents();
  readApiReadiness();
})();
