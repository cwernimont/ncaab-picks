# Better weights inside the season's ratings

**Hypothesis:** the live ratings weigh last season as a fixed 5 games, fade old games on one curve, and take every point at face value. Setting the prior's size and fade,
recency, blowouts, shooting luck, schedule strength and home court one at a time should cut the margin's error a little. Registered in `lab/IDEAS.md` (test W) before any run.

**Data:** results only. 30,421 games in 2018-2023 to choose, 18,960 in 2024-2027 (through Dec 21) to grade, once. Each season's first day is left out (no team factors yet).
The harness matches the live projections with live settings (917 games: margins within 0.011 points, totals within 0.028) and refits the live formula to nearly the same numbers.
Deleting later games and scrambling the day's own scores changes no morning's rating. Study: `python -m lab.studies.rating_weights [check|explore|holdout]`.

## Result

**Each step on 2018-2023**, change in the margin's squared error (live: 128.7). Each season is projected by a formula fit on the other five:

| Step | Kept | Added in order [95%] | Alone, from live |
|---|---|---|---|
| Prior size and fade, offense and defense | nothing; 5 games, no fade, is the best | | |
| Prior for pace (judged on totals, live 284.4) | 2.5 games, halving every 20 games played (was 5) | total -1.42 [-1.88, -0.96] | the same |
| Recency | half-life of 90 days | -0.05 [-0.10, +0.02] | -0.04 [-0.10, +0.02] |
| Recency for pace (judged on totals) | full to day 10, 40% from day 40 | total -0.87 [-1.13, -0.61] | total +0.15 [-0.12, +0.43] |
| Blowouts | nothing | | |
| 3-point luck | in the ratings (25% off offense, 50% off defense) instead of in the formula | -0.10 [-0.22, +0.02] | -0.09 [-0.21, +0.03] |
| Free-throw luck | 25% off offense, 50% off defense | -0.19 [-0.27, -0.11] | -0.22 [-0.31, -0.13] |
| Own-season 3P% target, schedule strength, mismatches | nothing | | |
| Home court | 0.011 (was 0.012) | -0.09 [-0.15, -0.03] | -0.06 [-0.12, -0.01] |
| **All together** | | **-0.45 [-0.63, -0.28]**, better in 6 of 6 seasons | total -2.95 [-3.64, -2.27] |

Blowouts: capping surprises, which is not the version killed on 2026-12-18 (halving every margin past 20), does nothing either (+0.01 [-0.04, +0.05] at best).

**Holdout: fails the registered mark.** New ratings and refit formula against the live model:

| | Games | Margin squared error, live | new | Change [95%] | Total, change [95%] |
|---|---|---|---|---|---|
| 2024 | 5,583 | 129.3 | 129.2 | -0.12 [-0.57, +0.33] | -1.7 [-3.3, -0.0] |
| 2025 | 5,615 | 131.5 | 131.4 | -0.12 [-0.59, +0.31] | -2.5 [-4.4, -0.6] |
| 2026 | 5,616 | 133.7 | 133.8 | +0.11 [-0.39, +0.59] | +0.2 [-1.6, +2.0] |
| 2027 so far | 2,146 | 160.5 | 159.1 | -1.32 [-2.87, -0.06] | -3.6 [-6.4, -0.5] |
| **All** | 18,960 | 134.8 | 134.6 | **-0.19 [-0.47, +0.08]** | **-1.6 [-2.6, -0.5]** |
| First 60 days | 8,540 | 149.0 | 148.5 | -0.49 [-1.02, +0.00] | -3.2 [-4.9, -1.6] |
| Days 60-119 | 8,637 | 123.9 | 123.9 | -0.01 [-0.33, +0.30] | -1.1 [-2.4, +0.2] |
| Day 120 on | 1,783 | 119.9 | 120.3 | +0.39 [-0.08, +0.93] | +4.2 [+1.1, +7.3] |

- Three of four seasons are lower and totals are not worse, but the range for all games includes zero. The average miss doesn't move (9.15 to 9.14 points).
- **The live model had a head start.** Its formula was fit on 2016-2026, so it has seen three of the four holdout seasons. With both formulas fit on 2018-2023 only, the new
  ratings are better by -0.34 [-0.60, -0.08], and lower in all four seasons. The docstring said before the first run that this fairer pair would not decide, so it doesn't.
- Totals improve either way (-1.6 against live, -2.7 [-3.6, -1.8] against the refit), early in the season, but get worse from day 120 against live. Totals were a guard in this test, not a pass mark.

**Against the lines**, share of our gap that shows up in the result, live to new:

| Line | Spreads | Totals |
|---|---|---|
| Consensus close 2018-23 (24,438 and 24,900) | +0.09 to +0.11 [+0.06, +0.17] | +0.20 to +0.35 [+0.27, +0.42] |
| DraftKings close 2026-27 (6,887 and 6,911) | -0.06 to -0.07 [-0.16, +0.03] | +0.07 to +0.06 [-0.07, +0.20] |
| DraftKings open 2026-27 (6,791 and 6,841) | +0.03 to +0.04 [-0.06, +0.14] | +0.38 to +0.49 [+0.35, +0.63] |

The 2018-23 formulas were fit on those same seasons. The openers are set against that morning's ratings, which can know a night of games the opener couldn't.

**After the holdout** (decides nothing), alone against the refit live formula: home court at 0.011 is worth -0.21 [-0.32, -0.11] and free-throw luck -0.13 [-0.24, -0.01], both in
the first 60 days. The 90-day half-life made things worse (+0.15 [+0.06, +0.24] inside the combination).

**Made after the first run:** the code was changed three times after looking at NBA explore results, before any college setting was tried. The changes that touch this desk: one longer or shorter
setting is tried when the end of a list wins (never needed here), and new Division I teams and changed conferences are treated as live treats them.

**Verdict:** keep watching; the live ratings stay. Two leads for a fresh test on games from 2026-12-23 on, formula fit on 2016-2026 like the live one: `HCA_EFF` 0.011 with
free-throw luck in the ratings, for margins, and the lighter pace prior, for totals. The new preseason prior from the team-history study (test H) changes the same early weeks, so
test these on top of it. 2024-2027 is used up.

**Hand-off:** none.
