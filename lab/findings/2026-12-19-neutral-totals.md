# Neutral-site totals on the edge projection: March runs under, the minor postseason over

**Hypothesis:** the [March study](2026-12-19-march.md) found that on the old efficiency
projection (`core.project`), neutral-site totals ran 2-3 points below the model relative to
campus games (March -1.10 vs +2.07, November -0.59 vs +1.32), and NIT/CBI/CIT totals ran
6.1 ±0.7 points above it. Teams shoot worse on unfamiliar floors and play slower in tournaments.
The live projection is now `quant/model/edge.py`, which has its own totals model (pace
interaction, 3P luck, FT and 3PA rates, conference scoring), so the gap had to be re-measured
before any fix. If it holds, a neutral-site total term should improve total MAE and gap share.

**Data:** the `model_edge` frame. That is every D1 game 2016-2027 from day 14, with morning
ratings and team factors: 53,287 games. Events come from ESPN scoreboard notes
(`lab/studies/march_data.py`, Feb 24 - Apr 10, 2016-2026): 2,636 neutral conference-tournament
games, 433 at campus sites, 664 NCAA games (First Four included) and 557 NIT/CBI/CIT and other
minor-postseason games. The 2,705 neutral games in November-December are the holiday events.
The edge model is fit walk-forward on earlier seasons' results:

- **Explore:** test seasons 2017-2023. Lines are the consensus close. Totals carry no side, so
  neutral sites stay in, which the spread work cannot do.
- **Holdout:** 2026 and 2027 through Dec 18, against the DraftKings open and close.

Study: `python -m lab.studies.neutral_totals [residual variants calib]` (about 30 s with warm
caches).

## 1. The residual on edge: it holds in March and the postseason, and fades in November-December

Actual total minus the edge projection, walk-forward, by month (mean ±95% CI, n):

| Month | Explore campus | Explore neutral | Holdout campus | Holdout neutral |
|---|---|---|---|---|
| Nov | -0.78 ±0.83 (1,634) | -2.23 ±1.18 (871) | +0.85 ±1.22 (864) | +0.03 ±1.51 (465) |
| Dec | -0.88 ±0.41 (6,216) | -1.80 ±1.42 (497) | -0.17 ±0.86 (1,494) | -0.34 ±3.14 (115) |
| Mar | +0.09 ±0.74 (1,961) | **-3.25 ±0.70 (2,038)** | +1.38 ±1.86 (281) | **-3.04 ±1.75 (332)** |

By event, with the market alongside. "Close - edge" shows the market prices the same gap.

| Event | Explore: actual - edge | close - edge | actual - close | Holdout: actual - edge | close - edge | actual - close | Pace actual/proj |
|---|---|---|---|---|---|---|---|
| Regular season, campus | -0.58 ±0.20 (27,933) | -1.19 | +1.12 | -0.01 ±0.46 (5,473) | -0.76 | +0.63 | 0.989 |
| Nov-Dec neutral (holiday) | -2.07 ±0.91 (1,368) | -1.55 | -0.14 | -0.05 ±1.36 (580) | -0.78 | +0.52 | 0.987 |
| Conf tourney, neutral | **-3.51 ±0.78** (1,600) | -3.05 | -0.25 | **-3.31 ±2.01** (268) | -2.83 | -0.48 | 0.980 |
| Conf tourney, campus | -0.71 ±1.84 (291) | -1.62 | +1.43 | -3.02 ±4.91 (32) | -1.93 | -1.09 | 0.980 |
| NCAA incl. First Four | **-3.11 ±1.64** (397) | -2.52 | -1.16 | -2.24 ±3.34 (67) | -3.39 | +1.14 | 0.982 |
| NIT/CBI/CIT, other minor | **+3.68 ±1.87** (331) | +2.60 | +0.58 | +3.45 ±5.02 (38) | +2.74 | +0.71 | 0.993 / 1.012 |

The edge model's own totals terms close about a third of the old gap; the rest survives:

- **March and April neutral sites:** about -3.3 on both samples, against about 0 on campus.
  - Neutral conference tournaments were negative in every explore season: -5.05, -4.54, -4.85,
    -3.94, -0.99, -4.41 and -1.14 for 2017-2023, then -3.31 in 2026.
  - The NCAA tournament was negative in 6 of 7 seasons.
  - Pace is 0.980-0.982 of projected, against 0.989 on campus. That explains about 1.1 of the
    3.3 points; worse shooting explains the rest.
- **Holiday events:** -2.07 on explore, but it is unstable from season to season. The 2017-2023
  values were -6.88, -1.16, -1.30, -2.40, +2.69, -2.23 and -0.61, then -0.46 in 2026 and +0.41 in
  2027. On the holdout it is gone (-0.05 ±1.36, n=580).
- **Minor postseason:** +3.7 on both samples. The pre-edge study measured +6.1. The edge model's
  conference and FT terms take some of it, because these are low-major teams.
- **The market knows all of it.** Actual minus close is within about 1 point of zero in every
  event, so this is projection accuracy, **not a betting edge**. But it matters to us: before the
  fix, the edge model's |gap| ≥ 4 total side at neutral conference tournaments went 231-234
  (explore) and **29-53, 35.4% (2026 DK close)**. Those were overs the model liked because it ran
  3 points high.

## 2. Fixes, walk-forward

Each variant adds columns to the edge totals regression, ridge-fit exactly as `edge.PARAMS` is,
on earlier seasons only:

- `neutral`, `neutral_x` (a factor on the pace total), `post` (minor-postseason tag),
  `neutral+post` and `events` (a dummy per event type) were specified before the first run.
- `post` and `events` use ESPN event tags, which a live snapshot does not carry. So `postL`
  replaces the tag with the flag the snapshot can know (section 3). Those live-able variants,
  `neutral+postL`, `split` (neutral Nov-Feb and neutral Mar-Apr as separate terms) and
  `late+postL`, were added **after** the first run had shown the holdout.

Gap share is the slope of (actual - line) on (model - line), 95% CI, over all games.

| Variant | Explore total MAE | Explore gap share @close | Holdout total MAE | Holdout @DK close | Holdout @DK open | 2027 MAE |
|---|---|---|---|---|---|---|
| edge (before) | 13.282 | +0.250 ±0.068 | 13.541 | +0.070 ±0.127 | +0.401 ±0.143 | 13.518 |
| neutral (additive) | 13.270 | +0.283 | 13.534 | +0.075 | +0.406 | 13.552 |
| neutral_x (factor, about ×0.985) | 13.269 | +0.285 | 13.533 | +0.076 | +0.407 | 13.556 |
| neutral+post (ESPN tags) | 13.266 | +0.284 | 13.529 | +0.077 | +0.410 | - |
| events (ESPN tags) | 13.266 | +0.280 | **13.521** | **+0.083** | **+0.421** | - |
| neutral+postL | 13.267 | +0.283 | 13.532 | +0.073 | +0.406 | 13.553 |
| split | 13.269 | +0.284 | 13.527 | +0.078 | +0.414 | 13.533 |
| split+postL | 13.267 | +0.283 | 13.525 | +0.076 | +0.413 | 13.533 |
| **late+postL (adopted)** | **13.268** | **+0.277 ±0.070** | **13.523** | **+0.077 ±0.129** | **+0.415 ±0.143** | **13.517** |

- **Rerun after rebasing on main.** Main had rebuilt the 2027 prior, and 6 more finals came in
  (holdout n=6,121). Explore is unchanged. Holdout goes from edge to late+postL as MAE 13.538 →
  13.520, DK close +0.067 → +0.074, DK open +0.406 → +0.421, with 2027 MAE 13.501 → 13.501.
  PARAMS are unchanged.
- **Every neutral variant beats edge on every pooled measure**, explore and holdout.
- **The plain neutral term hurts the season in progress.** 2027 total MAE goes 13.518 → 13.552:
  it takes 2 points off holiday games that no longer run low, leaving them +1.57 on the holdout.
- **late+postL** puts the term only on March-April neutral games and adds the live
  minor-postseason flag. It is the only variant that leaves 2027 untouched (13.517), and it is
  best or second best on holdout MAE and on gap share at the open among the live-able ones.
- **Selection caveat:** choosing it over `split` was informed by the holdout's
  November-December numbers. Explore alone also shows the holiday term to be unstable, but the
  holdout margin between `late` and `split` is not clean out of sample. Both beat edge
  everywhere.
- **Fitted coefficients:** stable across folds. March-April neutral ran -0.8 (2017 fold), then
  -1.8 to -2.5 from 2018 on. Minor postseason ran +3.4 to +5.2. The production fit on 2016-2026
  is **-2.54** and **+4.52**.
- **Residual after the fix:**
  - Neutral conference tournaments: -1.66 / -0.98.
  - NCAA: -1.22 / +0.10.
  - Minor postseason: +0.46 / +0.13.
  - Campus: -0.65 / -0.11.
- **Model-side totals at |gap| ≥ 4 against the close:**
  - Neutral conference tournaments: explore 231-234 → 124-113 (52.3%); 2026 29-53 → 16-16.
  - NCAA: explore 34-43 → 19-11.
- **`lab.studies.model_edge`, its own grading (explore with neutral sites dropped):**
  - Total MAE: 13.282 → 13.268 explore, 13.541 → 13.523 holdout.
  - Gap share at the close: +0.296 → +0.304 explore, +0.070 → +0.077 holdout. At the DK open,
    +0.401 → +0.415.
  - The opener total rule at gap ≥ 4 goes from 56.5%, +7.7% ROI (n=1,194) to **57.8%, +10.2%
    ROI (n=1,188)**. At gap ≥ 3 it goes from 55.0%, +4.9% to 55.8%, +6.3%.
  - Spreads are unchanged, because margins are untouched.

### Separate slate calibration for neutral games: not adopted

One total scale per day (the live `slate_calibration`), compared with separate scales for
neutral and campus games. Neutral games use the neutral-only scale when the day has at least
`CALIBRATE_MIN_GAMES` neutral games with a line, and the pooled scale otherwise. Results are on
the adopted model, calibrated to the line being graded:

| | Explore MAE | Explore gap @close | Holdout MAE (cal. to close) | Holdout gap @close | Holdout MAE (cal. to open) | Holdout gap @open |
|---|---|---|---|---|---|---|
| raw | 13.268 | +0.277 | 13.523 | +0.077 | 13.523 | +0.415 |
| pooled (live) | 13.244 | +0.179 | 13.497 | +0.015 | 13.501 | +0.389 |
| split | 13.245 | +0.177 | 13.492 | +0.022 | 13.501 | +0.384 |

With the neutral term in the model, a split scale adds nothing: it is worse on explore and mixed
on holdout. On the old edge model (no term), split did help a little on holdout (13.506 → 13.494).
The term already does that job.

Side note for Betting, outside this study's question: slate calibration lowers gap share
everywhere (explore +0.277 → +0.179 at the close; holdout open +0.415 → +0.389). It pulls the
model toward the line it is about to be compared with. The opener rule should keep using raw
`proj` totals, as it does.

## 3. A minor-postseason flag the desk can use

The snapshot has no event name, but `quant.model.edge.minor_postseason` gets most of the way
from what it does have:

- **After Selection Sunday** (the Sunday between March 11 and 17), every campus game is
  NIT/CBI/CIT. All 664 NCAA games are at neutral sites.
- **Neutral games after Selection Sunday** are flagged when either team has already played a
  campus game since then. That catches NIT quarterfinals onward.
- **2016-2026 coverage:** 448 of 557 minor-postseason games are flagged, with no NCAA game
  flagged. The misses are neutral-site first games, mainly the CBI in Daytona since 2022. ESPN's
  event notes in the snapshot would catch those (Data hand-off below).

`annotate` writes it as `proj.minor_post` (true or false; older snapshots lack it). The
warehouse carries it as `games.proj_minor_post`, and it is in `docs/CONTRACTS.md`. The
projection's +4.52 term uses the same flag, so training and live agree.

Should the desk skip these games? The model's information there is no better than elsewhere:
residual SD is 11.35 on margins and 17.29 on totals, against 11.18 and 16.81 on campus. After the
fix, the model's total side at |gap| ≥ 4 against the close went 18-26 (explore) and 6-5 (2026).
Pre-2026 consensus spreads are half sign-flipped, and the events experiment with rules. **The
recommendation stands: skip them, or treat them as low confidence.** That is the desk's call
(`quant/betting` untouched).

## Verdict

- **Adopted** in `quant/model/edge.py`, with PARAMS refit on 2016-2026 by
  `python -m lab.studies.model_edge fit`:
  - Neutral site in March-April: **-2.54** points on the total.
  - Minor postseason (live flag): **+4.52**.
  - Total MAE improves on both explore and holdout, and gap share improves at the consensus
    close, the DK close and the DK open. Margins are unchanged.
- **Not adopted:**
  - A neutral term for every month: it hurts 2027, because the holiday gap is gone.
  - A multiplicative neutral factor: it adds nothing over the additive term.
  - Separate neutral slate calibration.
- **Effect on today's slate (2026-12-19, 83 games, run on a private copy of store data):**
  - Neither new term fires in December. The refit shifts every total by +0.09 to +0.20 points
    (mean +0.15), mostly through the constant and early-season coefficients.
  - The total scale is ×0.989 and the spread scale ×0.978.
  - No game is flagged minor_post.
  - The opener total plays at gap ≥ 4 (raw `proj` against `first`) are the same 10 games as
    before, all overs; each gap grows by 0.1-0.2 points.
  - Picks: none (paused).
- **First live test: March 2027.** About 330 neutral conference-tournament and NCAA games, plus
  about 50 minor-postseason games.

**Hand-offs (for the lead to file):**

1. **div:data:** put ESPN's event headline (`competitions[0].notes[0].headline`) into the snapshot
   game record (for example `event`), so the minor-postseason flag also catches neutral-site first
   games (CBI). `edge.minor_postseason` can then use it. The warehouse column
   `proj_minor_post` was added in this change (contract carried through).
2. **div:betting:** use `proj.minor_post` to skip or down-weight NIT/CBI/CIT games. The March
   conference-tournament both-tired under (outlier board, THIN) is unaffected: the new term
   lowers the model's total there too, which agrees with it.
3. **div:site:** no new work. `web/js/stats.js` still shows the efficiency model, which is the open
   edge hand-off. When it moves to edge, include the two new total terms.
