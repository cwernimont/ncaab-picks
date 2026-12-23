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
- Two sets of numbers per game: `proj` (the live ratings, what the site shows) and `proj.rules` (the ratings the betting rules were
  tested on). Rules read the second through `rules_view`. Moving a rule to the live numbers makes it a new rule with a new record.
- Sign conventions in `docs/CONTRACTS.md` are law; `tests/test_money_math.py` enforces them.
- Projections are frozen once written (`annotate` never overwrites `proj`). That keeps
  the research dataset honest about what we knew in the morning.
- Change a setting only with evidence: a Research-tab study or a `lab/findings/` write-up,
  cited in the commit message.
- If you change the projection formula, update `web/js/stats.js` (`project`, `league`) to match,
  and tell Site.

## Known issues
- Over full seasons the raw projection is not compressed (actual margin = 0.99x model,
  2016-2025). The 1.05-1.10 slate scales seen in November-December come from prior shrinkage;
  slate calibration handles them, so there is no formula fix to make. Totals run ~0.9 pts low,
  but no fixed correction beats raw on holdout MAE (lab/findings/2026-12-18-model-review.md).
- Projection is `PROJECTION = "edge"` (`edge.py`): the efficiency model with half of each
  team's 3P% deviation regressed out of AdjO/AdjD, four-factor gaps on the margin, and a
  totals model (pace interaction, 3PA/FT rates, FT%, conference scoring). Team factors come
  from the season game log as of the morning (`edge.team_factors`). Coefficients in
  `edge.PARAMS`, refit with `python -m lab.studies.model_edge fit` (2027 left out).
  `web/js/stats.js` `edgeProject()` mirrors it from the site's `model.json` (Site re-checks parity
  when `edge.py` changes; tell Site).
- No measurable edge over the closing line, hence MODEL_WEIGHT 0.05 at the close. Against the
  DraftKings opener the edge model's gap share is +0.20 (spreads) and +0.40 (totals), CIs clear
  of zero, 2026-27; the efficiency model's was ~0 on spreads
  (lab/findings/2026-12-19-model-edge.md).
- Backtest tools: `lab.studies.model_edge` (walk-forward model comparison, open vs close,
  priced bets), `lab.studies.model_daily` (cached daily ratings, all seasons in parallel),
  `model_review`, `model_ratings_grid`, `model_residual`, `betting_backtest --seasons ...`.
  Before 2026 the logged lines are ESPN consensus or other models' numbers: use DraftKings, or
  consensus away from neutral sites.
- Ratings come from Data (`quant/data/ratings.py`, our ESPN box-score engine). Early-season
  ratings lean on a preseason prior worth `PRIOR_GAMES` games. Ratings settings are testable with
  `python -m lab.studies.ratings_backtest <season> [--grid]`; changes go through Data.

Open work: issues labeled `div:model`.
