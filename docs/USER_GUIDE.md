# TREASURE dashboard user guide

## Workbench layout

The dashboard is organized into five workspaces: Overview, Risk lab, Validation, Model inputs, and Reserve strategy. The navigation bars highlight the section currently in view. On smaller screens, the section links remain horizontally scrollable instead of collapsing the page into an unreadable menu.

The top-right API indicator checks `GET /api/health/ready` once when the page loads. **API READY** confirms that the local service and required dashboard assets are available. It does not imply a bank connection, live data feed, or a successful financial analysis.

## Quick-adjust sliders

The Model inputs workspace includes synchronized slider controls for:

- Forecast horizon (1–365 days)
- Monte Carlo paths (100–10,000)
- Stress inflow haircut (0–100%)
- Stress outflow multiplier (1–5×)

Changing a slider updates the matching numeric field; editing the numeric field updates the slider. The existing server-side validation remains authoritative. Run analysis to apply the revised assumptions to the forecast, stress scenarios, policy checks, and reserve frontier.

## Scenario inspector

After an analysis completes, the severe-liquidity scenario is selected for inspection by default. Select any scenario row with a mouse, Enter, or Space to update the detail strip below the scenario table. The strip displays the scenario description, inflow haircut, outflow multiplier, buffer-breach probability, insolvency probability, and P05 ending cash. These values are the results from the current model run, not independent data feeds.

## Command palette

Open the command palette with **Ctrl+K** (Windows/Linux), **Command+K** (macOS), the command button, or the slash key when focus is not in an editable field.

Search the available actions to jump to a workspace, run the model, export the current forecast, or change dashboard density. Use the arrow keys to move between search results and Enter to activate a command. Escape closes the palette and returns focus to the button that opened it.

## Compact view

The Compact view button reduces vertical spacing in cards and panels. The preference is stored in the browser's local storage on the current browser profile. It does not change model assumptions or API calculations. Select Comfortable view to restore standard spacing.

## Keyboard and motion accessibility

The dashboard includes a skip-to-content link, visible keyboard focus, accessible status announcements, keyboard-operable scenario selection, and command-palette focus restoration. Animations and smooth scrolling are reduced when the operating system requests reduced motion.

## Data and decision boundary

TREASURE continues to run its local, seeded decision-support model. Currency selection changes display formatting only; it does not convert currencies. API readiness does not confirm access to banks, ERPs, payment rails, or market data. Review the [model assumptions](MODEL_ASSUMPTIONS.md), [operations guide](OPERATIONS.md), and [API contract](openapi.yaml) before relying on outputs.
