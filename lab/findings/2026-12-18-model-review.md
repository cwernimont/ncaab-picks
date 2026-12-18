# Model review: 13 seasons of settings, the honest MODEL_WEIGHT, and a market-residual model

**Hypothesis:** the model's settings (home court, prior, recency, calibration, MODEL_WEIGHT)
were set from one season or by hand; fit across 2015-2027 they should close some of the gap
to the closing line, and the part of a model-vs-market gap that is real should be measurable
by segment. Odd inputs (box-score extras, ATS form, transforms of the gap) might predict what
the close gets wrong.

**Data:** every D1 game 2015-2027 (66,000+), each projected from that morning's ratings
(`lab/studies/model_daily.py`, games from day 14 of each season). Priors for 2016-2026 built
for this study (2015 has none). Explore = 2016-2025, holdout = 2026-2027.
Studies: `lab/studies/model_review.py`, `model_ratings_grid.py`, `model_residual.py`,
`ratings_backtest.py`, `betting_backtest.py`.

**Which lines are lines.** Before 2026 ESPN's logged "line" is not DraftKings: 28,659 games
carry a `consensus` number (no prices, timing unknown), 3,955 a numberFire and 603 a
TeamRankings figure. Those two are other models' projections, not markets. And consensus lines
at neutral sites are sign-flipped about 5% of the time (95 of 1,867 non-conference neutral
games have the model at 8+ for one side and the "line" making that side the underdog; the
result sides with the model 80% of the time). Every market number below uses DraftKings, or
consensus away from neutral sites. With the bad rows in, the model looked 38-87% "right"
against the line; that was the data.

## Result

**1. Speed.** `rt.compute` for a full-season day: 1.33 s → 0.28 s cold, 0.19 s warm-started.
A season of daily ratings ~20-40 s, 13 seasons in parallel ~2.5 min, then cached: a repeat
2027 betting replay takes 0.35 s. Along the way: without a prior the old solver never
converged. Its plain iteration has an eigenvalue of exactly -1 (scale every AdjD up and every
AdjO comes back down), so it returned one phase of a two-step oscillation after 200 sweeps
(AdjO/AdjD/tempo swinging 0.26 on Mar 1, 18.7 on Nov 20). The level of AdjO vs AdjD was also
undetermined (AdjO/c, AdjD·c fit equally well). Fixed: geometric-mean steps, level pinned at
mean AdjO = mean AdjD. With a prior (the live path) results are unchanged within 0.01.

**2. Home court (`HCA_EFF`).** Ratings and priors rebuilt at each value:

| HCA_EFF | explore margin MAE | explore model-close home lean | holdout margin MAE | holdout lean | holdout mean abs(model - close) |
|---|---|---|---|---|---|
| 0.014 (was) | 8.996 | +0.58 | 9.450 | +0.47 | 2.378 |
| 0.013 | 8.982 | +0.31 | 9.433 | +0.20 | 2.283 |
| **0.012** | **8.973** | **+0.04** | **9.420** | **-0.07** | **2.212** |
| 0.011 | 8.969 | -0.22 | 9.413 | -0.34 | 2.166 |

0.012 zeroes the explore home lean against the market and against results (actual minus model
on home games -0.15 ±0.11); the holdout agrees. Changed (about 3.4 points a game instead of 3.9).

**3. Prior and recency** (ratings settings, Data's; margin / total MAE, explore || holdout):

| Setting | explore | holdout | actual ÷ model margin |
|---|---|---|---|
| Prior from a final that already contains last season's prior (what `quant prior` does) | 9.013 / 13.399 | 9.529 / 13.688 | 1.035 |
| **Prior from a data-only final** (how 2027's was built) | **8.996 / 13.416** | **9.450 / 13.719** | **1.000** |
| data-only, regress 0.2 | 8.993 / 13.436 | 9.431 / 13.752 | 0.966 |
| PRIOR_GAMES 2 / 8 / 12 (chained) | 9.085 / 9.049 / 9.129 | 9.554 / 9.628 / 9.790 | 0.93 / 1.11 / 1.18 |
| REGRESS 0.45 (chained) | 9.084 | 9.655 | 1.083 |
| No recency weighting | 9.007 / 13.423 | 9.499 / 13.709 | |
| RECENCY (20, 60, 0.5) | 9.019 / 13.386 | 9.544 / 13.680 | |
| current (40, 80, 0.6) | 9.013 / 13.399 | 9.529 / 13.688 | |

PRIOR_GAMES 5 and REGRESS 0.3 hold up. The prior should be built from last season's ratings
*without* its own prior (the chained prior double-counts and is what compresses the model).
Recency weighting doesn't help margins (none is best) but helps totals (shorter is best): tempo
and scoring level drift through a season, team strength mostly doesn't. Both are Data's
settings: hand-off below.

**4. Compression is not structural.** Over full seasons the raw projection is not compressed:
actual margin = 0.99 × model (2016-2025), the close = 0.97-0.99 × model. The 1.05-1.13 slate
scales seen live are early-season shrinkage from the prior (2027 to date: 1.08-1.10). A fixed
scale fit on explore does nothing on holdout (margin MAE 9.190 vs raw 9.191); the slate
calibration helps a little (9.153) because it adapts to the early-season shrinkage. Totals:
the model runs ~0.9 points low most seasons, but neither a fixed scale nor a linear fix beats
raw totals on holdout MAE. No formula change; `web/js/stats.js` unaffected.

**5. The honest MODEL_WEIGHT.** Slope of (result - close) on (model - close), ±1 s.e., at the
new HCA:

| Segment | spread explore | spread holdout | total explore | total holdout |
|---|---|---|---|---|
| all | +0.056 ±0.032 | -0.069 ±0.056 | -0.014 ±0.042 | +0.007 ±0.060 |
| first 45 days | +0.045 ±0.051 | -0.037 ±0.078 | +0.025 ±0.066 | -0.026 ±0.089 |
| days 45-90 | +0.043 ±0.052 | -0.286 ±0.106 | -0.044 ±0.068 | +0.036 ±0.112 |
| day 90+ (Feb-Mar) | +0.105 ±0.071 | +0.167 ±0.130 | -0.033 ±0.089 | +0.038 ±0.123 |
| conference | +0.073 ±0.041 | -0.101 ±0.087 | -0.039 ±0.053 | +0.071 ±0.086 |
| non-conference | +0.030 ±0.052 | -0.047 ±0.075 | +0.025 ±0.068 | -0.054 ±0.084 |
| neutral (DK only) | n/a | +0.055 ±0.166 | n/a | -0.038 ±0.136 |
| abs(spread) < 5 | +0.125 ±0.052 | -0.037 ±0.096 | +0.033 ±0.070 | +0.166 ±0.095 |
| abs(spread) 12+ | +0.052 ±0.064 | -0.019 ±0.096 | -0.060 ±0.086 | -0.034 ±0.121 |

Nothing reliably above zero. `MODEL_WEIGHT` 0.35 → **0.05** (the top of the evidence). At 0.05
almost nothing clears MIN_EV: 19 bets in 2026-27 at the close (all price-driven), none on
today's slate. Picks are paused anyway.

**6. Against the opening line.** DraftKings' open moves toward our number by the close
(slope 0.09-0.14 after dropping openers more than 5 points from the close; 56-61% of moves go
our way), so betting the open shows positive CLV (+0.36-0.41 pts in the replay). But results
don't follow: result-vs-open slope -0.05 ±0.07 (2026) and +0.03 ±0.11 (2027) on spreads.
The market drifts toward rating-based numbers without the result agreeing, so **CLV against
the open is not evidence of edge for this model.** The spectacular raw numbers (6+ point gaps
at the open win 62%) are bad opener records: the line moves 9-10 points "our way" on those.

**7. Market-residual model** (ridge on 174 inputs: the gap, gap², gap³, gap × early / neutral /
conference / big spread, rating pace, every `lab.features` input; penalty picked on 2022-23).
Explore R² vs trusting the close: +0.013 (spreads), +0.016 (totals). Holdout: -0.0009 and
-0.0004. Betting its side at the close on holdout: 50.4% (n=3,354) for spreads, 50.4%
(n=4,635) for totals. Dead as a whole.

**Positive outliers, reported as found (none clears the protocol's bar yet):**
- Residual model, spreads, only its strongest calls (abs(pred) ≥ 2 points): holdout 58.3% ±6.8%
  (n=204, +11.4% at -110); explore in-sample 61.4% (n=775). Interval's low end is 51.5%. Keep watching.
- Fade teams that have been covering: home team's ATS cover average minus the away team's
  (`d_cover_avg`) against the close residual r = -0.023 (t = -3.5) explore, -0.044 (t = -3.3)
  holdout; `d_ats_rate` -0.017 / -0.047, `a_cover_avg` +0.016 / +0.047. Holds in both.
- Home favourites cover less (`home_fav`): r = -0.021 (t = -3.2) / -0.032 (t = -2.5). Holds.
- Offensive rebounding allowed (`d_orb_d`): -0.025 / -0.027 (t = -2.1). Holds; no obvious story.
- Totals: home defense's forced turnovers (`h_to_d`): -0.015 / -0.032. Holds, weak.
- Late season (day 90+) is the one segment where the model's gap is positive in both halves
  (+0.105 ±0.071 / +0.167 ±0.130). Pooled ~0.12 ±0.06.
These are tiny (r ≈ 0.02-0.05, a few tenths of a point); each needs its own pre-registered
study with prices before it touches money.

**Verdict:** promote two settings: `HCA_EFF` 0.014 → 0.012 and `MODEL_WEIGHT` 0.35 → 0.05.
Compression: no formula change (keep slate calibration). Residual model: dead; the outliers
above go to IDEAS for the lab. Effect on 2026-27 replays (close): before 1,005 bets,
-9.9% ROI (-182u); after 19 bets, -0.9u. Today's slate (2026-12-18, 32 games): home lean vs the
line +0.29 → -0.05; picks 4 → 0.

**Hand-off (Data):** (1) `quant prior` should build next season's prior from a data-only final
(`rt.compute(rows, end, {})`), as 2027's was; (2) recency: test none for AdjO/AdjD and a short
curve for tempo; (3) ESPN consensus lines at neutral sites carry sign flips, and 1.3% of
DraftKings opening spreads (4.5% of opening totals) sit more than 5 points from the close; the
biggest of those look like bad records: flag or drop them in the game log.
