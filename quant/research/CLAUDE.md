# R&D lab, published side

Studies here run every day and power the dashboard's Research tab. Experiments live
in `/lab` until they've earned a spot here. Read `/lab/CLAUDE.md` for the full protocol.

**Owns:** `quant/research/`.
**Consumes:** every snapshot with lines and a result (`load_rows()`), and the ledger.
**Produces:** `report()`, exported as `site/data/research.json` (shape in `docs/CONTRACTS.md`), and
`outliers.json`, the Research tab's positive-outlier board: refresh it with
`python -m lab.studies.outlier_board --publish` after a new `python -m lab.scan --board` run.

## Rules
- Every number carries its sample size. Under ~300 games, say so on the page.
- A study joins `report()` only after it ran in `lab/` with a holdout split, and its
  write-up is in `lab/findings/`.
- When you add a key to `report()`, update `web/js/views/research.js` to show it,
  in the same PR or via a `div:site` hand-off.
- When a study says a Model or Betting setting is wrong, open a `handoff` issue for that
  division with the numbers. Don't change their config yourself.
