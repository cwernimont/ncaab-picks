# What do a team's past seasons say about it now?

**Hypothesis:** the preseason rating uses last season's final rating and nothing else. Where a team finished in earlier years, which way it was heading,
its late form, its postseason and its conference should place it better in the first weeks, before this season's games take over.

**Data:** results only for the ratings. 31,021 games in 2018-2023 to choose, 19,291 in 2024-2027 (through Dec 21) to grade, once. Season S learns
only from seasons before S; every game is projected from games before its day, with the live solver and edge formulas. Registered in `lab/IDEAS.md`,
and in detail in the study's docstring, before any run. Study: `python -m lab.studies.team_history [check|explore|holdout|after|now]`.

## Result

**Passes every registered condition.** Change in squared error a game, new preseason rating minus live one (below zero is better), 95% range:

| Season | Games | Margin, all games | Games, first 60 days | Margin, first 60 days | Total, all games |
|---|---|---|---|---|---|
| 2024 | 5,695 | -2.35 [-4.43, -0.96] | 2,260 | -5.57 [-10.00, -2.35] | +0.31 [-0.71, +1.34] |
| 2025 | 5,726 | -2.26 [-4.21, -0.91] | 2,229 | -6.50 [-10.69, -3.59] | +0.03 [-0.96, +0.99] |
| 2026 | 5,722 | -2.49 [-3.98, -1.30] | 2,234 | -5.73 [-9.05, -2.92] | -0.26 [-1.88, +1.17] |
| 2027 | 2,148 | -8.39 [-14.26, -3.51] | 2,148 | -8.39 [-14.26, -3.51] | -2.63 [-6.11, +0.65] |
| all | 19,291 | -3.04 [-4.17, -2.06] | 8,871 | -6.53 [-8.62, -4.51] | -0.27 [-1.01, +0.43] |

The live margin error is 136.24, so this is 2.2% off it. The average miss goes from 9.19 to 9.10 points, and from 10.01 to 9.77 this season. The gain is
early: 10.27 to 9.82 points in the first two weeks, 9.75 to 9.68 in the next two, 9.17 to 9.10 to day 60, and nothing after (-0.07 [-0.36, +0.20],
10,420 games). It doesn't pick more winners (78.9% and 78.8% in the first two weeks, 70.0% and 70.0% after day 60). It gets the size of the gap closer.

**What each item added (2018-2023).** One at a time, in the registered order; kept if the margin's error fell overall and in 4 of 6 seasons:

| Item | All games | First 60 days | Seasons better | |
|---|---|---|---|---|
| Last season with fitted weights | -0.33 | -1.05 | 6 of 6 | keep |
| Ratings two to four years back | -0.66 | -1.30 | 6 of 6 | keep |
| Finishing rank and win share | 0.00 | +0.11 | 3 of 6 | drop |
| Four-year trend | 0.00 | -0.01 | 2 of 6 | drop |
| Last 10 games against the whole season | 0.00 | +0.01 | 3 of 6 | drop |
| NCAA tournament field and wins | +0.02 | +0.05 | 3 of 6 | drop |
| Average of all known seasons | -0.01 | +0.02 | 2 of 6 | drop |
| Next season's conference | -0.20 | -0.40 | 4 of 6 | keep |
| Teams with no last season | -0.16 | -0.30 | 4 of 6 (no change in the other 2) | keep |
| Prior worth 7 games, not 5 | -0.13 | -0.20 | | chosen |

All together on 2018-2023: -1.47 [-2.05, -0.93], and -3.25 [-4.53, -2.06] in the first 60 days.

- **Finishing position, trend, late form and March add nothing** once the ratings are in. The older ratings already hold them: they say a team's level
  is steadier than one season shows, so a team that jumped or crashed last year usually comes part of the way back.
- **Predicting the final rating itself** (net points per 100 possessions, 2,076 team-seasons): typical error 7.64 live, 7.49 with fitted weights, 7.09 with
  older seasons and conference. On 2024-2026 (1,084): 8.64 to 7.57.

**Is it only a wider spread?** No. Live projections are too small early (actual margins 1.22 times the projected in the first two weeks, 1.11 now). With
both versions rescaled from earlier seasons the gain is -2.24 [-3.06, -1.51], and -4.88 [-6.41, -3.41] in the first 60 days.

**Against the lines: no proof of an edge.** Share of the model's gap to the line that turned out real:

| Line | Games | Live | New |
|---|---|---|---|
| Consensus close 2018-2023, spread | 24,912 | +0.075 [+0.017, +0.135] | +0.115 [+0.054, +0.176] |
| DraftKings close 2026-27, spread | 6,889 | -0.049 [-0.150, +0.066] | -0.023 [-0.145, +0.112] |
| DraftKings open 2026-27, spread | 6,793 | +0.042 [-0.085, +0.205] | +0.128 [-0.028, +0.304] |
| DraftKings open, first 60 days, spread | 3,319 | -0.010 [-0.144, +0.174] | +0.039 [-0.150, +0.249] |
| DraftKings open 2026-27, total | 6,843 | +0.396 [+0.246, +0.537] | +0.438 [+0.300, +0.566] |

Most of what the history knows is in the line already: the model moves closer to it (average early gap to the close 2.64 to 2.18 points). In the first 60
days the new version misses by 9.58, the live one by 9.75, the close by 9.28 (3,402 games). Fewer early gaps means fewer early model bets.

**Made after the first run** (no choice changed): on 2024-2027 older seasons and conference did most of the work (-0.91 with fitted weights alone, -2.24 with older
seasons, -3.08 with conference, -3.15 with the missing teams). Seven games against five was a wash there (-3.04 against -3.15). Scaled to each day's lines, as the desk
does, the early gain is smaller but holds: -2.86 [-4.88, -0.92] on 3,402 games.

## The recipe

Each value is against that season's average team, more is better. Fitted for 2027 on 3,854 team-seasons:

| | Offense last year | Defense last year | Pace last year | 2 back | 3 back | 4 back | Conference |
|---|---|---|---|---|---|---|---|
| Offense | 0.38 | 0.14 | | 0.11 | 0.08 | 0.09 | 0.24 |
| Defense | 0.08 | 0.38 | | 0.14 | 0.05 | 0.06 | 0.24 |
| Pace | | | 0.51 | 0.08 | 0.02 | 0.04 | 0.01 |

Conference is last season's average rating of the other teams in the league it plays in **this** season. An unknown item is filled with what last season
alone would suggest. A team missing last season uses its latest earlier one (the Ivy League after 2021). A Division I newcomer starts at the average
first season of the 17 before it: 5.5 below average on offense, 6.3 on defense. Today neither gets a preseason rating at all.

**What it couldn't see:** coaches, transfers, recruits and returning minutes. ESPN's log has none, and nothing stands in for them. The first season with games is 2015, so 2018's weights
rest on two seasons. The edge formula's own weights were fitted through 2026 with the live prior, the same in both versions, which favors the live one if anything.

**Verdict:** promote. A better rating for November and December, not a bet that pays by itself.

**Hand-off:** done in `quant/data/history.py`, in plain Python; it gives this study's prior to rounding (0.01) for every rated team, 2018-2027. It feeds the live ratings, projections and rankings only.

**The betting rules do not use it (checked while building, after the holdout).** The four opener rules that read our projection, replayed on 2026-27 openers with evening information, on the plain prior and on the new one:

| | Bets, plain | Bets, new | Worth of the line moves, plain | new | Change [95%] |
|---|---|---|---|---|---|
| `edge-luck-spread-open` | 120 | 69 | +5.4 units | +2.3 | -3.1 [-5.1, -1.0] |
| `edge-luck-total-open` | 488 | 309 | +25.1 | +17.6 | -7.5 [-11.2, -3.9] |
| `edge-spread-open` | 643 | 547 | +7.6 | +9.0 | +1.4 [-3.2, +6.2] |
| `edge-total-open` | 929 | 870 | +22.1 | +18.2 | -3.9 [-8.6, +0.8] |
| All four | 2,180 | 1,795 | +60.2 | +47.1 | **-13.1 [-23.1, -3.2]** |

The 901 bets it drops were worth +1.7% each, the 516 it adds +0.4%. A better forecast of the score is not a better bet against the opener. Part of this may be that the rules were found on the plain ratings, which flatters
them there. So `proj.rules` keeps the plain-prior numbers (249 of 249 paper bets on 2026-12-18 to 22 are unchanged), and each rule's record stays one rule. A rule on the new ratings would be a new rule, judged on new games.
