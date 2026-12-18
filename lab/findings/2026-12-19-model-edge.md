# Model edge: 3P% luck, four factors and a totals model; the edge is at the opener

**Hypothesis:** the model has no edge over the close
([model review](2026-12-18-model-review.md)) because it's the same efficiency projection
everyone runs. Openers are hung off ratings like ours. What sharper bettors add before the
close is the stuff a plain AdjO/AdjD model gets wrong. 3P% is mostly luck, especially
opponents' 3P% allowed (the KenPom/Torvik observation). The four factors carry matchup
information the efficiency product averages away. Totals depend on shooting mix, FT rate and
conference scoring habits, not only on tempo times efficiency. A model with those should
(a) project better and (b) carry information the **opening** line lacks, even if the close
has it. Also tested: a day-of-season MODEL_WEIGHT schedule, margin damping and a pace
interaction.

**Data:** every D1 game 2016-2027 from day 14 of each season, each projected from that
morning's ratings (`lab.studies.model_daily`) and morning team factors. The factors are
season-to-date four factors, 3PA/FT rates, 3P% and FT%, shrunk 3 games toward the league
and opponent-adjusted additively. That's 53,287 games. Walk-forward: each test season is
predicted by a model fit only on earlier seasons' **results**, never on lines (2024-25 train
but are never graded).

- **Explore:** test seasons 2017-2023, graded against the consensus close with neutral sites dropped.
- **Holdout:** 2026 and 2027 through Dec 17, graded against the DraftKings open and close at their real prices.

Study: `python -m lab.studies.model_edge [models seasons weight timing bets fit]`
(about 2 minutes, factors cached in `lab/out/factors/`).

## Result

### 1. Models, walk-forward (gap share = slope of result-minus-line on model-minus-line, 95% CI)

| Model | Margin MAE (explore / holdout) | Total MAE (explore / holdout) | Spread gap share @close (explore / holdout) | Total gap share @close (explore / holdout) | Holdout gap share @DK open (spread / total) |
|---|---|---|---|---|---|
| base (current efficiency model) | 8.836 / 9.243 | 13.289 / 13.605 | +0.039 ±0.065 / -0.069 ±0.110 | -0.014 ±0.082 / +0.007 ±0.118 | +0.005 ±0.119 / +0.226 ±0.158 |
| damping (fit a cap c and a slope past it) | 8.835 / 9.227 | same | +0.043 / -0.066 | same | +0.008 / +0.226 |
| **3P luck** (half of 3P% deviation, off and def, out of AdjO/AdjD) | 8.811 / 9.210 | **13.228** / 13.541 | +0.095 ±0.065 / -0.009 ±0.108 | +0.079 / +0.001 | +0.116 ±0.110 / +0.328 ±0.163 |
| 3P luck, raw (not opponent-adjusted) 3P% | 8.808 / 9.198 | 13.233 / 13.551 | +0.094 / -0.005 | +0.073 / +0.003 | +0.121 / +0.333 |
| four-factor projection alone | 8.968 / 9.431 | 13.343 / 13.679 | +0.056 / +0.020 | +0.125 / +0.036 | +0.091 / +0.246 |
| four factors stacked with efficiency | 8.834 / 9.234 | 13.302 / 13.595 | +0.056 / -0.046 | +0.181 / +0.051 | +0.044 / +0.339 |
| pace interaction (log tempos, product, gap) | 8.836 / 9.243 | 13.350 / 13.683 | same as base | -0.166 / -0.052 | +0.005 / +0.065 |
| conference totals adjustment alone | same as base | 13.360 / 13.624 | same as base | +0.131 / +0.060 | +0.005 / +0.275 |
| spread+ / totals+ (pre-specified bundle) | 8.801 / 9.161 | 13.280 / 13.537 | **+0.117 ±0.068** / +0.023 ±0.126 | **+0.288 ±0.077** / +0.080 ±0.128 | **+0.195 ±0.127** / **+0.414 ±0.143** |
| **edge** (the bundle minus the variance term; adopted) | **8.801 / 9.161** | 13.282 / **13.541** | **+0.117 ±0.068** / +0.023 ±0.126 | **+0.296 ±0.077** / +0.070 ±0.127 | **+0.195 ±0.127** / **+0.401 ±0.143** |

- **spread+** is the 3P-luck margin plus four-factor gaps (eFG, TO, ORB, FTr, each side's
  adjusted offense against the other's adjusted defense), ridge-fit to the margin.
- **totals+** is a ridge fit of the total on the pace-model total, the 3P-luck total, the
  matchup's 3PA rate and 3PA-rate gap, FT rate, FT%, the conference scoring adjustment, the
  two teams' opponent-adjusted variance (SD of earlier games' actual-minus-projected totals)
  and an early-season flag.
- **edge** drops the variance term. Live, that term would need every earlier game's morning
  projection, which we don't keep. Its coefficient was +0.09 points per point of SD, and
  dropping it changes nothing material.

Fitted settings were stable across the walk-forward folds:

- **3P luck:** α = 0.5 for defense and offense in every fold (grid 0 to 1). Treat half of a
  team's 3P% deviation as luck. Defense is not luckier than offense here, unlike the folklore.
- **Damping:** no damping. Past 16-20 points the slope *rises* (+0.18), so blowouts are
  under-projected, not over-projected; MAX_ABS_SPREAD already handles that. Not adopted.
- **Four factors:** the eFG and turnover gaps carry the margin signal (0.14 and -0.18 points
  per percentage point) on top of the luck-adjusted efficiency margin (0.91).
- **Pace:** the tempo interaction term is real in possessions (0.92-0.94 on lh × la: two
  slow teams play slower than the product says), but it doesn't help totals MAE alone. It
  matters only inside totals+.
- **3PA rate:** the 3PA-rate gap the outlier hunt flagged gets -0.005 points per point: no
  signal once 3P luck is regressed. FT rate: -0.075 per point (more FTs, slightly lower
  totals than the efficiency product implies). Conference: coefficient 1.2 on the shrunk
  conference residual; the table is in `quant/model/edge.py`.

Per season (margin MAE base → edge): edge wins or ties in 8 of 9 test seasons. On totals, edge
is worse than base in 2017 and 2019, when it was trained on only one to three seasons. It is
better in every season from 2020 on: 2026 13.60 → 13.55, 2027 13.61 → 13.52.

**Edge beats the current model on every measure, explore and holdout**, so it's adopted
(`PROJECTION = "edge"`). On totals MAE alone, plain 3P luck is better on explore (13.228); edge
wins on holdout MAE and on gap share everywhere.

### 2. Where the edge is: the DraftKings opener, not the close

Model side at DraftKings' real prices, 2026 + 2027 holdout, no close-based filters. Only the
desk's guardrails apply: |spread| ≤ 20, gap ≤ MAX_RAW_EDGE.

| Model | Entry | Spread gap ≥ 3 | Spread gap ≥ 4 | Total gap ≥ 3 | Total gap ≥ 4 |
|---|---|---|---|---|---|
| base | open | 49.9% ±3.4, ROI -5.5% (n=812) | 48.6%, -7.8% (329) | 53.0% ±2.4, +1.0% (1,625) | 53.1%, +1.1% (859) |
| base | close | 51.2%, -2.8% (1,041) | 47.8%, -9.5% (446) | 50.2%, -4.3% (2,310) | 49.8%, -5.2% (1,483) |
| **edge** | **open** | **55.6% ±3.7, ROI +5.5% (n=687)**; 2026 56.7%, 2027 53.6% | **58.1% ±6.0, +10.4% (258)** | **55.0% ±2.2, +4.9% (2,034)**; 2026 54.8%, 2027 55.7% | **56.5% ±2.8, +7.7% (1,194)**; 2026 56.2%, 2027 57.4% |
| edge | close | 50.8%, -3.7% (715) | 50.9%, -3.6% (273) | 49.9%, -4.9% (2,128) | 49.3%, -6.0% (1,250) |

Checks on the edge-at-the-open result:

- **Bad opener records aren't the edge.** With openers more than 5 points from the close
  dropped (a filter that peeks), edge still wins: spreads at gap ≥ 3 go 55.4%, +5.1% (n=668);
  totals at gap ≥ 4 go 55.8%, +6.3% (n=1,088).
- **The line moves our way.** Mean CLV from open to close is +1.0 to +1.3 points on spreads
  and +0.9 to +1.9 on totals, about double the base model's (+0.6). The sharp money between
  the open and the close is pricing what edge prices.
- **It isn't one side of the market.** Edge totals at the open win 56% on overs and 56-57% on
  unders, in both seasons, against open base rates of 49.6% and 50.0% overs. Spreads: away
  dogs 56% / 55%; the home-side splits vary by season.
- **Slate calibration** to the opening lines leaves it intact: spreads 58.9% / 54.0%,
  totals 54.4% / 56.6%.
- **Caveats:**
  - Openers exist only in 2026-27, so this is a two-season holdout with no explore
    counterpart. The explore evidence is the gap share against the consensus close, which
    is probably not a true closing number.
  - Thresholds (2/3/4 and 3/4/6) were set before looking, but several were looked at.
  - DraftKings openers carry low limits.
  - Our pipeline sees `first` (the first line we capture, 10:07 ET at the earliest), not
    necessarily the open.

### 3. Day-of-season MODEL_WEIGHT schedule (against the close)

Gap share by day of season, 95% CI, base model:

| | <30 | 30-60 | 60-90 | 90+ |
|---|---|---|---|---|
| explore spread | -0.001 ±0.131 | +0.080 ±0.124 | +0.031 ±0.129 | +0.041 ±0.146 |
| holdout spread | -0.042 ±0.222 | -0.100 ±0.180 | -0.295 ±0.264 | +0.167 ±0.256 |
| edge, explore spread | +0.042 | +0.199 ±0.129 | +0.131 ±0.133 | +0.075 ±0.145 |
| edge, holdout spread | +0.043 | -0.065 | -0.231 | **+0.377 ±0.289** (2026 only) |
| edge, explore total | +0.263 ±0.163 | +0.191 ±0.161 | +0.315 ±0.141 | +0.400 ±0.154 |
| edge, holdout total | -0.040 ±0.261 | -0.026 ±0.234 | +0.231 ±0.291 | +0.159 ±0.244 |

- **The schedule loses.** A schedule fit walk-forward (each bucket's slope from earlier test
  seasons, clipped to [0, 0.5]) is scored by squared error of close + w × (model − close)
  against the result. It is worse than a constant 0.05 on explore: +0.068 vs -0.010 MSE
  against trusting the close (base), +0.018 vs -0.047 (edge). On holdout, base is +0.065 vs
  +0.062 and edge +0.132 vs +0.001. Only day 90+ on holdout improves, by 0.04-0.14 MSE points.
- **Late season holds only on one side.** The late-season gap is positive in every split
  (base +0.041 explore and +0.167 holdout; edge +0.075 and +0.377). Its CI excludes zero only
  for edge on the 2026 holdout, which is one season, 1,985 games. In this walk-forward
  framing (test seasons 2017-23, day 14+, cleaned lines) the review's explore +0.105 shrinks
  to +0.041.
- **2027 has no late season yet** (season day 47 on Dec 17), so 2027 can't grade it until February.

Verdict: no schedule. Keep a flat MODEL_WEIGHT at the close.

### 4. Entry timing: open vs pregame vs close

- **No pregame data.** The pregame line (`snapshots.pregame_line`, 60 minutes before tip)
  has no data: the store branch holds one snapshot (2026-12-18), and its games have no line
  history yet. n = 0. It needs the hourly runs to accumulate, then re-run `timing`.
- **Open vs close:** gap share for edge at the open vs at the close:

  | | Spread at open | Spread at close | Total at open | Total at close |
  |---|---|---|---|---|
  | 2026 | +0.223 ±0.165 | +0.067 ±0.156 | +0.536 ±0.168 | +0.126 ±0.152 |
  | 2027 | +0.158 ±0.203 | -0.055 ±0.217 | +0.058 ±0.270 | -0.057 ±0.233 |

  For base it's flat: spreads -0.033 / +0.054 at the open. The model's information shows at
  the open and is gone by the close.

## Verdict

**Promote the edge projection** (`quant/model/edge.py`, `PROJECTION = "edge"`). It beats the
efficiency model on margin MAE, total MAE and gap share, on explore and holdout. **Keep watching**
the opener strategy: it is the first model result with a CI clear of zero against a real book.

| | Spread at the open | Total at the open |
|---|---|---|
| Gap share, 2026-27 pooled | +0.195 ±0.127 | +0.401 ±0.143 |
| Model side, gap ≥ 3 (spread) / ≥ 4 (total) | 55.6% (n=687) | 56.5% (n=1,194) |

Both seasons are positive at the open. At the close nothing excludes zero on holdout, so
MODEL_WEIGHT 0.05 stays for close-priced bets. Dead: the day-of-season schedule, margin
damping, pace interaction alone, and the four-factor projection alone.

**Proposed segment-specific weights:** these are for the lead and the Betting desk to
decide; PICKS_PAUSED stays.

- **Spread at the opener or first line:** about 0.15 (CI 0.07-0.32). With σ = 11, a pick
  needs a gap of about 7 points to clear MIN_EV 3%.
- **Total at the opener or first line:** about 0.30 (CI 0.26-0.54). With σ = 15, that's
  about 5 points.
- **At the close:** keep 0.05.
- **Shadow-book rule:** start tracking now, as `entry: open|first`: edge side when the gap
  to the first line is ≥ 3 (spread) or ≥ 4 (total).

**Effect on today's slate (2026-12-18, 32 games, re-projected on a copy of store data):**

- **Projections:** margins move 1.0 point on average (mean -0.46 toward the away side), totals 1.6 points.
- **Calibration:** spread x1.047 → x1.050, total x0.998 → x0.995.
- **Picks:** 0 (paused, and none clear MIN_EV at weight 0.05).
- **Opener-rule plays:** four, all totals overs, three of which have moved our way since the
  open: San Jose St. @ Stanford (over 142.5, gap +6.0), Missouri @ Indiana (over 147.5, +4.0),
  Pepperdine @ Montana (over 137.5, +4.4) and Belmont @ Bradley (over 130.5, +6.6).

**Hand-offs (for the lead to file):**

1. **div:site:** `web/js/stats.js` `project()` no longer matches the live projection. The
   Matchup tab needs per-team adjusted factors to match it, or a note that it shows the
   efficiency model. The site could export them from `quant.model.edge.team_factors`; raw
   3P% works as well as adjusted (holdout margin MAE 9.198 vs 9.210).
2. **div:data:**
   - Optional: put 3P% luck regression into `ratings.py` itself. α = 0.5 on offense and
     defense, weighted by games/(games + PRIOR_GAMES); raw 3P% works.
   - Record `projection` in the snapshot's `params` for the audit trail.
3. **div:betting:** shadow-book rule for the edge model at the first line, as above.
4. **div:research:** re-run `python -m lab.studies.model_edge timing bets` once snapshots
   carry pregame history, and when 2027 reaches February (late season).
