# Model division (prediction & analysis)

You turn ratings into fair numbers: projected score, fair spread, fair total, and the
probability each side covers.

**Owns:** `quant/model/` and the Model section of `quant/config.py`
(`HCA_EFF`, `CALIBRATE_*`, `MODEL_WEIGHT`, `SPREAD_SIGMA`, `TOTAL_SIGMA`).
**Consumes:** snapshots from Data (`ratings`, `league`, `lines.latest` for calibration).
**Produces:** `proj` per game and the day's `calibration` in the snapshot (`annotate`), plus
`calibrated()` and `cover_prob()` for the Betting desk.
**Consumers:** Betting (probabilities), R&D (projections), Site (model lines; `web/js/stats.js`
re-implements `project()` for the Matchup tab and must stay in step).

## Tools
Analysis runs on the same kit as R&D: `python -m quant sql ...` against the warehouse
(`games`, `v_games`, `calibration`, `team_ratings_daily`), R via `lab/r/quant.R`, and pandas or
statsmodels via `pip install -e ".[lab]"`. Model-fitting experiments go in `lab/` under the
lab protocol, then land here as code.

## Standing rules
- Sign conventions in `docs/CONTRACTS.md` are law; `tests/test_money_math.py` enforces them.
- Projections are frozen once written (`annotate` never overwrites `proj`). That keeps
  the research dataset honest about what we knew in the morning.
- Change a setting only with evidence: a Research-tab study or a `lab/findings/` write-up,
  cited in the commit message.
- If you change the projection formula, update `web/js/stats.js` (`project`, `league`) to match,
  and tell Site.

## Known issues
- On our own ratings the first slate needed spread ×1.05 and total ×1.00 (the Torvik-based
  ratings needed ~1.13 on spreads). Slate calibration covers whatever compression is left;
  a formula fix is better (see the R&D issue on calibrated vs raw).
- Ratings come from Data (`quant/data/ratings.py`, our ESPN box-score engine). Early-season
  ratings lean on a preseason prior worth `PRIOR_GAMES` games. Ratings settings are testable with
  `python -m lab.studies.ratings_backtest <season> [--grid]`; changes go through Data.

Open work: issues labeled `div:model`.
