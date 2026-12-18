# Outlier hunt: every odd statistic, pair and wild blend as a betting rule

**Hypothesis:** the efficiency model doesn't beat DraftKings' close
([betting backtest](2026-12-18-betting-backtest.md)), so any edge has to come from something
the line doesn't price. Books price ratings, injuries and money; they may not price technical
fouls, teams that build leads and blow them, paint-heavy offenses into shot-blocking defenses,
opponents' free-throw luck, ATS momentum, vig shading, rematches, or the calendar. A blind
scan over all of it, with outrageous weights allowed, finds whatever carries signal; placebo
features and a no-skill expectation say how much of what it finds is noise.

**Data:** ESPN game logs 2015-2027 (`data/games/*.csv`), 43,172 games with a closing spread
(2024 and 2025 have no lines; totals are thin before 2018). Closing lines before 2024 are ESPN's
"consensus" line (no prices, no opener); 2026-27 are DraftKings with open, close and prices.
Every feature is point-in-time: built from each team's earlier games that season only
(`lab/features.py`, 325 numeric features + 9 categorical, including 4 placebos).
Pre-2026 neutral-site spreads are dropped from every spread result and ATS history: up to a third
of them are pinned to the wrong team ([situations study](2026-12-18-situations-and-market.md)).
Before that cleaning the kitchen-sink ridge looked like the board's best spread rule on both
splits; after it, it fades (see below). Totals are unaffected.

Three splits, each tuned on explore and graded once on holdout:

| Split | Explore | Holdout | Targets |
|---|---|---|---|
| A | 2015-2023 (31.7k spread / 26.8k total games) | 2026-27 DraftKings (6,072 / 6,059) | cover, over |
| B (era) | 2015-2020 | 2021-2023 (~10.9k / 12.9k) | cover, over |
| C | 2026 | 2027 through Dec 17 (1,334) | cover_open, over_open, and vig-skew/line-move features at the close |

**Method** (`python -m lab.scan --board --target cover over cover_open over_open --pairs 30 --composite`):
for every feature, the best "top or bottom 20% -> bet a side" rule on explore; every level of
each categorical (conference, month x conference, weekday, spread band...); products of the
top-30 features (435 pairs); and four blends:
*wild* (best of 4,000 random weight vectors drawn from {-5..5} on the top-10 features: the
owner's "outrageous weights"), *wild_top5_avg*, a cross-fitted OLS on the same 10, and a
kitchen-sink ridge on every feature. Holdout ROI is at the book's real prices (2026-27).
Benjamini-Hochberg q over every rule tried. Labels: **HOLDS** (holdout beat 52.38% and the side's
own holdout base rate), **BASE** (beat 52.38% only because that side won more that season),
**FADES**, **THIN** (< 100 holdout games). About 6,200 rules were tried across the splits.

## Result

### First, how much is noise

| Target | Positive outliers (explore > 52.38%) | HOLDS | HOLDS expected from no skill at all | Placebos that held |
|---|---|---|---|---|
| cover (A) | 91 | 6 | 13 | 0 |
| over (A) | 88 | 12 | 8 | 0 |
| cover_open (C) | 248 | 84 (+34 BASE) | 91 | 0 of 1 |
| over_open (C) | 299 | 48 | 59 | 0 |

The count of survivors is what chance alone would produce, on every target. No placebo
(name length, game-id hash) even beat break-even on explore; their best was 51.7%. So the
board as a whole is noise. Individual rows below are worth watching only where they repeat
across eras or have a reason to exist, and even those carry q = 0.41 or worse: nothing here
is statistically established.

### The outrageous weights

| Blend | Target | Explore | Holdout | ROI |
|---|---|---|---|---|
| wild (best of 4,000) | cover, A | 54.3% / 6,345 | 51.0% / 1,004 | -2.6% |
| wild | over, A | 54.6% / 5,353 | 48.8% / 1,537 | -6.8% |
| wild | cover, B | 55.2% / 4,106 | 51.2% / 2,074 | -2.2% |
| wild | over, B | 55.1% / 2,769 | 50.5% / 2,339 | -3.5% |
| wild | cover_open, C | 58.0% / 948 | 57.6% / 399 | +9.9% |
| wild | over_open, C | 56.9% / 945 | 52.9% / 297 | +0.9% |
| ridge, every feature | cover, A | 54.2% / 6,345 (cross-fit) | 51.4% / 1,133 | -2.1% |
| ridge, every feature | cover, B | 54.2% / 4,106 (cross-fit) | 52.9% / 2,157 | +1.1% |
| ridge, every feature | over, B | 53.2% / 2,769 (cross-fit) | 53.5% / 2,001 | +2.2% |

Wild weights against the closing line: explore 54-55%, holdout 49-51%, every time. They fit
noise. Against the 2026 opener the wild blend held (57.6%, n=399), but it is built from ATS-form
features and rides 2027's away-team tilt at the open (see below); one season, 399 games.

### Outlier board

Positive outliers that HOLD, best evidence first (full list, all 725 with every label, in
`lab/out/outliers.json` and `lab/out/scan_*.csv`; regenerate with `python -m lab.studies.outlier_board --all`).
"Split" is the split the rule was found on; "Era" is the same feature, chosen independently
on 2015-20, graded on 2021-23.

| # | Rule | Target | Split | Explore win / n | Holdout win / n | Lift vs side's base | Holdout ROI | q | Label | Era split (2015-20 -> 2021-23) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `home dog of 12+ (c_spread_bucket = [12,inf)) -> bet home` | cover | A | 54.5% / 668 | 58.1% / 105 | +9.1% | +10.7% | 1.00 | HOLDS | HOLDS 55.2% -> 53.6% n=291 |
| 2 | `MAAC conference game (c_conf_pair = Metro) -> bet under` | over | A | 53.2% / 666 | 63.8% / 152 | +13.3% | +21.9% | 1.00 | HOLDS | HOLDS 53.2% -> 53.1% n=322 |
| 3 | `MAAC home team (c_home_conf = Metro) -> bet under` | over | A | 52.4% / 805 | 64.5% / 197 | +14.0% | +23.1% | 1.00 | HOLDS | HOLDS 52.2% -> 52.7% n=372 |
| 4 | `MAAC road team (c_away_conf = Metro) -> bet under` | over | A | 53.3% / 889 | 57.1% / 233 | +6.6% | +9.1% | 1.00 | HOLDS | HOLDS 53.9% -> 52.6% n=397 |
| 5 | `NEC road team (c_away_conf = NEC) -> bet under` | over | A | 55.6% / 455 | 60.4% / 159 | +9.9% | +15.2% | 1.00 | HOLDS | HOLDS 52.9% -> 58.3% n=228 |
| 6 | `Summit home team (c_home_conf = Sum) -> bet over` | over | A | 56.3% / 648 | 54.4% / 125 | +4.9% | +4.0% | 0.90 | HOLDS | HOLDS 54.5% -> 58.2% n=325 |
| 7 | `Big South home team (c_home_conf = BSth) -> bet over` | over | A | 52.9% / 656 | 60.4% / 134 | +10.9% | +15.4% | 1.00 | HOLDS | HOLDS 51.7% -> 53.8% n=368 |
| 8 | `Ivy road team (c_away_conf = Ivy) -> bet away` | cover | A | 53.4% / 685 | 56.6% / 129 | +5.6% | +8.6% | 1.00 | HOLDS | HOLDS 52.3% -> 56.8% n=176 |
| 9 | `c_home_conf = NEC -> bet under` | over | A | 55.5% / 353 | 52.8% / 108 | +2.3% | +0.9% | 1.00 | HOLDS | HOLDS 55.3% -> 55.7% n=183 |
| 10 | `c_conf_pair = ACC -> bet over` | over | A | 53.5% / 905 | 53.1% / 177 | +3.6% | +1.4% | 1.00 | HOLDS | HOLDS 51.1% -> 55.8% n=455 |
| 11 | `c_away_conf = SWAC -> bet under` | over | A | 52.4% / 826 | 52.8% / 246 | +2.4% | +1.1% | 1.00 | HOLDS | HOLDS 51.0% -> 53.5% n=465 |
| 12 | `prev_margin >= 9 -> bet away` (rematch: home team won the first meeting by 9+) | cover | A | 52.7% / 2,156 | 55.6% / 376 | +4.6% | +6.2% | 1.00 | HOLDS | FADES 53.1% -> 51.5% n=1,001 |
| 13 | `d_tp_o >= 3.89 -> bet away` (fade the better 3-point-shooting home team) | cover | A | 52.5% / 6,345 | 52.7% / 1,274 | +1.8% | +0.6% | 0.23 | HOLDS | FADES 53.0% -> 51.3% n=2,097 |
| 14 | `c_away_conf = ASun -> bet over` | over | A | 52.7% / 728 | 54.5% / 198 | +5.0% | +4.2% | 1.00 | HOLDS | FADES 50.3% -> 45.2% n=440 |
| 15 | `c_conf_pair = Horz -> bet over` | over | A | 52.4% / 666 | 53.8% / 132 | +4.3% | +2.6% | 1.00 | HOLDS | FADES 51.5% -> 44.3% n=361 |
| 16 | `c_away_conf = AE -> bet under` | over | A | 52.6% / 517 | 53.4% / 174 | +3.0% | +1.9% | 1.00 | HOLDS | FADES 57.7% -> 48.6% n=290 |
| 17 | `a_ats_rate <= 0.381 -> bet away` (back road teams that keep failing to cover) | cover_open | C | 54.7% / 928 | 58.2% / 392 | +4.9% | +11.1% | 1.00 | HOLDS | n/a (no openers before 2026) |
| 18 | `d_ats_rate >= 0.167 -> bet away` | cover_open | C | 56.1% / 929 | 56.2% / 381 | +2.9% | +7.3% | 1.00 | HOLDS | n/a |
| 19 | `wild: 2*d_ats_rate - d_tp_o - d_cover_avg + 3*a_ats_rate + 0.5*a_cover_avg + 2*a_over_avg + 2*a_ftr_d + a_ou_rate - 2*h_chaos, bottom 20% -> bet away` | cover_open | C | 58.0% / 948 | 57.6% / 399 | +4.3% | +9.9% | 0.01 | HOLDS | n/a |
| 20 | `d_tpr_o <= -6.73 -> bet under` (road team far more 3-happy than home) | over_open | C | 52.9% / 945 | 58.1% / 265 | +7.6% | +10.9% | 1.00 | HOLDS | n/a |
| 21 | `a_over_avg*d_home_stand <= -0.345 -> bet away` | cover_open | C | 53.1% / 917 | 59.6% / 297 | +6.3% | +14.1% | 1.00 | HOLDS | n/a |
| 22 | `a_ftr_d*x_orb <= -0.485 -> bet away` | cover_open | C | 53.0% / 948 | 58.0% / 367 | +4.7% | +11.0% | 1.00 | HOLDS | n/a |
| 23 | `h_ast_d <= 48 -> bet away` | cover_open | C | 52.4% / 948 | 58.0% / 307 | +4.7% | +10.7% | 1.00 | HOLDS | n/a |
| 24 | `s_ppg*d_tpr_o >= 0.512 -> bet under` | over_open | C | 52.8% / 945 | 56.6% / 279 | +6.1% | +8.3% | 1.00 | HOLDS | n/a |
| 25 | `a_ast_o >= 57.5 -> bet under` | over_open | C | 52.7% / 945 | 56.6% / 355 | +6.1% | +8.2% | 1.00 | HOLDS | n/a |
| 26 | `s_ft_o*d_opp_tech <= -0.459 -> bet under` (FT shooting x technical-foul gap) | over_open | C | 53.4% / 945 | 56.3% / 364 | +5.8% | +7.5% | 1.00 | HOLDS | n/a |
| 27 | `a_lead_ratio*a_ats_streak >= 0.448 -> bet away` | cover_open | C | 53.4% / 948 | 57.4% / 359 | +4.1% | +9.6% | 1.00 | HOLDS | n/a |
| 28 | `a_over_avg <= -3.73 -> bet away` | cover_open | C | 54.6% / 918 | 57.0% / 405 | +3.7% | +8.8% | 1.00 | HOLDS | n/a |
| 29 | `c_weekday = F -> bet under` | over_open | C | 53.3% / 330 | 56.5% / 147 | +5.9% | +7.7% | 1.00 | HOLDS | n/a |
| 30 | `open_skew_spread <= -0.0227 -> bet away` (opener priced toward the road side) | cover_open | C | 53.0% / 1,148 | 57.0% / 298 | +3.7% | +5.5% | 1.00 | HOLDS | n/a |

Rows 17-30 come from one season each way (2026 -> 2027, ~300-400 holdout games): under the
~300-game line, so treat them as noise until more of 2027 is in. Every split-C opening-line
"bet away" rule benefits from 2027 itself: away teams covered the opener 53.3% this season
(the base rate the "lift" column subtracts).

### Follow-ups across every season (`python -m lab.studies.outlier_followups`)

These look at seasons the scan already saw, so they are descriptive, not new out-of-sample tests.

**Big underdogs.** Home dogs of 12+ (true home games) cover 425-348 (55.0%) over 11 seasons,
above 50% in 8 of them (2021, the empty-arena season, is worst at 43%). Road dogs of 12+ cover
51.4% (n=6,570) and dogs of 7-11.5 cover 51.2%: the effect is specific to big *home* dogs.
2026 DraftKings: 56-40 (58.3%).

**ATS contrarian.** Betting against the side with the higher season cover margin
(|d_cover_avg| >= 3.7) wins 8,069-7,423 (52.1%), above 50% in all 11 seasons (50.3% to 54.9%),
but below the 52.38% break-even at -110 overall; at |d_cover_avg| >= 6 it is 52.5% (n=8,040).
Backing road teams with ATS rate <= .381 wins 52.6% (n=8,284), 10 of 11 seasons above 50%,
2026-27: 54.7% and 58.2%. In the scan these rules sit just under the board's bar
(explore 52.1%, below 52.38%), yet on 2026-27 they win: `a_ats_rate <= .375 -> away` 55.6%
(n=1,300, ROI +6.3%), `d_ats_rate >= .167 -> away` 55.4% (n=1,310, +5.9%), and again at the 2027
opener (58.2%, n=392). On the era split they fade (51.0%, 50.7%). A real,
consistent bias of about 2 points of win rate, too small to beat standard vig by itself;
worth it only at reduced juice or stacked with something else.

**Conference totals.** MAAC home unders 549-453 (54.8%; 2026: 104-52), NEC home unders 253-208
(54.9%), Summit home overs 433-340 (56.0%). Low-profile mid-major totals, as the
"Mid-major totals" idea guessed; each is a few hundred games a season.

**The kitchen-sink ridge** on the spread. Before the neutral-site cleaning it won both tails
on 2015-23 (54.6% / 54.9% cross-fit) and on the 2021-23 era holdout (54.7%, n=5,260), led by
`spread_vs_margins` (market spread vs the teams' season scoring margins), and looked like the
board's best spread rule. That was the flipped neutral-site lines: season margins "predicted"
games whose spread had the wrong sign. The correlation of `spread_vs_margins` with the cover
margin was -0.05 to -0.10 in 2015-2023 before cleaning; after it, -0.013 to +0.016 in every
season, the same as DraftKings 2026-27. Cleaned, the ridge wins 53.6% / 54.2% cross-fit on
2015-23, 52.9% on the era holdout, and 51.2% / 51.4% on 2026-27 (1,223-1,161, 51.3%): dead.

### Traps found (and fixed in the scanner)
- **Lookahead at the open.** `spread_move` / `total_move` (close minus open) "predict" the
  opening-line result at 57-60%. That is just the close being sharper than the open (CLV),
  unknowable when you bet the opener. Close-derived features are now barred from opening-line
  targets (`CLOSE_DERIVED` in `lab/scan.py`). It does say the line-movement direction is
  worth following when shopping for a stale number: that's the timing study, not this one.
- **Season base rates.** Away teams covered the 2027 opener 53.3%; rules that bet away looked
  good for free. Now measured as lift over the side's base rate (label BASE).
- **Flipped neutral-site spreads** (found by the situations study): they manufactured the
  ridge result above. `lab/features.py` now drops pre-2026 neutral spreads from cover targets
  and ATS histories.
- **Era drift.** Fixed thresholds from older seasons hit very different shares of games later
  (foul and pace levels moved). That's honest (the rule is the rule) but explains some holdout n's.

## Verdict

**Dead as a betting system; keep watching four outliers.** The board's survivors are no more
numerous than noise would give, and the wild-weight blends overfit every time against the close.
What repeats across eras and has a story:
1. **Big home dogs (12+)**: 55.0% over 11 seasons (773 games), held on both splits. Small yearly n
   (~70 games), so it needs the rest of 2027 before anyone stakes on it.
2. **Fade the ATS-hot side / back ATS-cold road teams**: above 50% in every season, ~52% overall,
   under the vig alone; 55.6% on 2026-27 DraftKings (n=1,300) and 58.2% at the 2027 opener (n=392),
   but 51% on 2021-23.
3. **Mid-major conference totals** (MAAC and NEC under, Summit over): ~55% across eras, a few hundred
   games each.
4. **The tech-foul / 3PA-gap / assist-rate totals at the open** (rows 20, 24-26): one season only.

No hand-off yet: none clears q < 0.1 or 200+ holdout games with a stable era result except the
ATS-contrarian family, which doesn't beat -110. Next: (a) re-grade rows 1-8, 17-30 when 2027 has
~3,000 more games (only then is that holdout fresh), (b) stack big-home-dog x ATS-contrarian x
conference totals and test as one portfolio at DraftKings prices, (c) fix or flag the flipped
pre-2026 neutral-site spreads at the source (Data), so every study stops filtering them itself.

**Hand-off:** none yet.
