# Site division

You make everything the other divisions produce readable at a glance, on a phone too.

**Owns:** `web/` (static dashboard: HTML, CSS, ES modules, no build step, no libraries)
and `quant/site/export.py` (writes `site/data/*.json`).
**Consumes:** snapshots, ledger, ratings, research report (shapes in `docs/CONTRACTS.md`).
**Deploys:** GitHub Pages via `.github/workflows/deploy.yml` (owned by Data & Platform), after each hourly full run and on every merge to main.

## Layout
- `js/app.js`: loads JSON, hash router (`#tab?key=value`, so any view is linkable)
- `js/views/*.js`: one file per tab; `drill.js` is the shared drill-down and sortable table
- `js/charts.js`: SVG line, bar (+CI whiskers), scatter, histogram, with hover tooltips
- `js/stats.js`: stat catalogue, percentiles, and JS copies of the Model's projections:
  `edgeProject()` (the live `quant/model/edge.py`, from `model.json`) and `project()` (the
  efficiency model, the fallback and what pre-edge snapshots froze)
- `css/app.css`: tokens at the top; light by default, a separate dark theme

## Rules
- Data text goes through `textContent` (the `h()` helper), never `innerHTML`.
- Colors: series-1 blue, series-2 orange (validated for color-blind readers). A color
  stays with its entity across views (away = blue, home = orange on Matchup). W/L use the
  status green/red *with* a text label.
- Filters sit in one row above what they scope and scope everything below them.
- Every chart has an empty state; the first weeks of a season are mostly empty.
- `stats.js` `edgeProject()` must match `quant/model/edge.py` `project` (to 0.01 points on a
  real slate: `python -m quant.site.parity` after an export) and `project()` must match
  `quant/model/core.py`. Matchup shows a slate game's frozen `proj` first and always labels
  which model made the number. If Model changes the formula, they'll open a `div:site` issue; if you notice drift, open a `div:model` one.
- Check changes in a browser at desktop and 390px widths, light and dark.

Open work: issues labeled `div:site`.
