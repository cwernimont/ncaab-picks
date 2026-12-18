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

Three splits, each tuned on explore and graded once on holdout:

| Split | Explore | Holdout | Targets |
|---|---|---|---|
| A | 2015-2023 (36k spread / 26k total games) | 2026-27 DraftKings (6,072 / 6,059) | cover, over |
| B (era) | 2015-2020 | 2021-2023 (12.8k / 12.9k) | cover, over |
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
| cover (A) | 90 | 4 | 9 | 0 |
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
| wild (best of 4,000) | cover, A | 54.1% / 7,282 | 48.9% / 1,637 | -6.6% |
| wild | over, A | 54.6% / 5,353 | 48.8% / 1,537 | -6.8% |
| wild | cover, B | 54.8% / 4,717 | 50.4% / 2,421 | -3.9% |
| wild | over, B | 55.1% / 2,769 | 50.5% / 2,339 | -3.5% |
| wild | cover_open, C | 58.0% / 948 | 57.6% / 399 | +9.9% |
| wild | over_open, C | 56.9% / 945 | 52.9% / 297 | +0.9% |
| ridge, every feature | cover, A | 54.9% / 7,282 (cross-fit) | 52.6% / 1,170 | +0.3% |
| ridge, every feature | cover, B | 55.0% / 4,717 (cross-fit) | 54.7% / 2,511 | +4.5% |

Wild weights against the closing line: explore 54-55%, holdout 49-50%, every time. They fit
noise. Against the 2026 opener the wild blend held (57.6%, n=399), but it is built from ATS-form
features and rides 2027's away-team tilt at the open (see below); one season, 399 games.

### Outlier board

Positive outliers that HOLD, best evidence first (full list, all 725 with every label, in
`lab/out/outliers.json` and `lab/out/scan_*.csv`; regenerate with `python -m lab.studies.outlier_board --all`).
"Split" is the split the rule was found on; "Era" is the same feature, chosen independently
on 2015-20, graded on 2021-23.

| # | Rule | Target | Split | Explore win / n | Holdout win / n | Lift vs side's base | Holdout ROI | q | Label | Era split (2015-20 -> 2021-23) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `home dog of 12+ (c_spread_bucket = [12,inf)) -> bet home` | cover | A | 56.7% / 774 | 58.1% / 105 | +9.1% | +10.7% | 0.41 | HOLDS | HOLDS 57.2% -> 56.1% n=314 |
| 2 | `MAAC conference game (c_conf_pair = Metro) -> bet under` | over | A | 53.2% / 666 | 63.8% / 152 | +13.3% | +21.9% | 1.00 | HOLDS | HOLDS 53.2% -> 53.1% n=322 |
| 3 | `MAAC home team (c_home_conf = Metro) -> bet under` | over | A | 52.4% / 805 | 64.5% / 197 | +14.0% | +23.1% | 1.00 | HOLDS | HOLDS 52.2% -> 52.7% n=372 |
| 4 | `MAAC road team (c_away_conf = Metro) -> bet under` | over | A | 53.3% / 889 | 57.1% / 233 | +6.6% | +9.1% | 1.00 | HOLDS | HOLDS 53.9% -> 52.6% n=397 |
| 5 | `NEC road team (c_away_conf = NEC) -> bet under` | over | A | 55.6% / 455 | 60.4% / 159 | +9.9% | +15.2% | 1.00 | HOLDS | HOLDS 52.9% -> 58.3% n=228 |
| 6 | `Summit home team (c_home_conf = Sum) -> bet over` | over | A | 56.3% / 648 | 54.4% / 125 | +4.9% | +4.0% | 0.90 | HOLDS | HOLDS 54.5% -> 58.2% n=325 |
| 7 | `Big South home team (c_home_conf = BSth) -> bet over` | over | A | 52.9% / 656 | 60.4% / 134 | +10.9% | +15.4% | 1.00 | HOLDS | HOLDS 51.7% -> 53.8% n=368 |
| 8 | `Ivy road team (c_away_conf = Ivy) -> bet away` | cover | A | 53.2% / 742 | 56.6% / 129 | +5.6% | +8.6% | 1.00 | HOLDS | HOLDS 52.1% -> 56.5% n=191 |
| 9 | `ridge on 303 features, bottom 20% -> bet away` (biggest weights: -0.83 spread_vs_margins, +0.43 spread, -0.32 d_cover_avg, -0.30 neutral) | cover | A | 54.9% / 7,282 | 52.6% / 1,170 | +1.7% | +0.3% | 0.00 | HOLDS | HOLDS 55.0% -> 54.7% n=2,511 |
| 10 | `d_cover_avg >= 3.72 -> bet away` (fade the side that's been beating the number) | cover | A | 52.5% / 7,241 | 54.2% / 1,318 | +3.3% | +3.8% | 0.10 | HOLDS | FADES 53.1% -> 51.3% n=2,746 |
| 11 | `c_home_conf = NEC -> bet under` | over | A | 55.5% / 353 | 52.8% / 108 | +2.3% | +0.9% | 1.00 | HOLDS | HOLDS 55.3% -> 55.7% n=183 |
| 12 | `c_conf_pair = ACC -> bet over` | over | A | 53.5% / 905 | 53.1% / 177 | +3.6% | +1.4% | 1.00 | HOLDS | HOLDS -> 55.8% |
| 13 | `c_away_conf = SWAC -> bet under` | over | A | 52.4% / 826 | 52.8% / 246 | +2.4% | +1.1% | 1.00 | HOLDS | HOLDS -> 53.5% |
| 14 | `c_away_conf = ASun -> bet over` | over | A | 52.7% / 728 | 54.5% / 198 | +5.0% | +4.2% | 1.00 | HOLDS | FADES -> 45.2% |
| 15 | `c_conf_pair = Horz -> bet over` | over | A | 52.4% / 666 | 53.8% / 132 | +4.3% | +2.6% | 1.00 | HOLDS | FADES -> 44.3% |
| 16 | `c_away_conf = AE -> bet under` | over | A | 52.6% / 517 | 53.4% / 174 | +3.0% | +1.9% | 1.00 | HOLDS | FADES -> 48.6% |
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

**Big underdogs.** Home dogs of 12+ cover 500-379 (56.9%) over 11 seasons, above 50% in 10
of them (2021, the empty-arena season, is the exception at 43%). Road dogs of 12+ cover 51.6%
(n=6,979) and dogs of 7-11.5 cover 51.4%: the effect is specific to big *home* dogs.
2026 DraftKings: 56-40 (58.3%).

**ATS contrarian.** Betting against the side with the higher season cover margin
(|d_cover_avg| >= 3.7) wins 8,700-8,003 (52.1%), above 50% in all 11 seasons (50.4% to 53.5%),
but below the 52.38% break-even at -110 overall. Backing road teams with ATS rate <= .381
wins 52.5% (n=8,668), 9 of 11 seasons above 50%, 2026-27: 54.7% and 58.2%. A real,
consistent bias of about 2 points of win rate, too small to beat standard vig by itself;
worth it only at reduced juice or stacked with something else.

**Conference totals.** MAAC home unders 549-453 (54.8%; 2026: 104-52), NEC home unders 253-208
(54.9%), Summit home overs 433-340 (56.0%). Low-profile mid-major totals, as the
"Mid-major totals" idea guessed; each is a few hundred games a season.

**The kitchen-sink ridge** wins both tails on 2015-23 (cross-fit 54.6% and 54.9%) and on the
2021-23 era holdout (54.7% and 54.7%, n=5,260), but only 51.9% and 52.6% on 2026-27 DraftKings
(1,297-1,185, 52.3%). Its main input is `spread_vs_margins` (market spread vs the teams'
season scoring margins). Why it dies: the old "consensus" closing lines are softer. The
correlation of `spread_vs_margins` with the cover margin is -0.05 to -0.10 in 2015-2023 and
about 0 in 2026-27 (DraftKings). Season scoring margins predicted where the consensus line was
wrong; DraftKings' close already has them. **Any era-split survivor built on team strength
is suspect for the same reason**; conference and calendar rules less so.

### Traps found (and fixed in the scanner)
- **Lookahead at the open.** `spread_move` / `total_move` (close minus open) "predict" the
  opening-line result at 57-60%. That is just the close being sharper than the open (CLV),
  unknowable when you bet the opener. Close-derived features are now barred from opening-line
  targets (`CLOSE_DERIVED` in `lab/scan.py`). It does say the line-movement direction is
  worth following when shopping for a stale number: that's the timing study, not this one.
- **Season base rates.** Away teams covered the 2027 opener 53.3%; rules that bet away looked
  good for free. Now measured as lift over the side's base rate (label BASE).
- **Era drift.** Fixed thresholds from older seasons hit very different shares of games later
  (foul and pace levels moved). That's honest (the rule is the rule) but explains some holdout n's.

## Verdict

**Dead as a betting system; keep watching four outliers.** The board's survivors are no more
numerous than noise would give, and the wild-weight blends overfit every time against the close.
What repeats across eras and has a story:
1. **Big home dogs (12+)**: 56.9% over 11 seasons (879 games), held on both splits. Small yearly n
   (~80 games), so it needs the rest of 2027 before anyone stakes on it.
2. **Fade the ATS-hot side / back ATS-cold road teams**: consistent every season, ~52%, under the
   vig alone; held on 2026-27 (54.2%, n=1,318) and on the 2027 opener.
3. **Mid-major conference totals** (MAAC and NEC under, Summit over): ~55% across eras, a few hundred
   games each.
4. **The tech-foul / 3PA-gap / assist-rate totals at the open** (rows 20, 24-26): one season only.

No hand-off yet: none clears q < 0.1 or 200+ holdout games with a stable era result except the
ATS-contrarian family, which doesn't beat -110. Next: (a) re-grade rows 1-8, 17-30 when 2027 has
~3,000 more games (only then is that holdout fresh), (b) stack big-home-dog x ATS-contrarian x
conference totals and test as one portfolio at DraftKings prices, (c) get the real pre-2024
closing lines (Data hand-off) so the era split stops flattering team-strength rules.

**Hand-off:** none yet.
