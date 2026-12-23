# Do college totals follow the league's scoring?

**Hypothesis:** the NBA desk's totals improved when they followed the league's current scoring and their own recent misses
(nba-picks `lab/findings/2026-12-23-league-level.md`). The college total also has a fixed starting number, so it might drift the same way. (#57)

**Data:** results only, no lines, for the projection: 36,645 games in 2016-2023 to choose, 16,838 in 2024-2027 (through Dec 21) to grade, once.
The bet test uses the opener replay (2026-2027, DraftKings, evening-before information). Registered in `lab/IDEAS.md` before any run.
Study: `python -m lab.studies.league_level [holdout|bets]`.

## Result

**Choice (2016-2023).** Recent misses won: half-life 10 days, shrunk as if 200 games had missed by nothing. The gain is small (squared error -0.95 a game
from 283.63), and nearly all of it comes from 2016 (-3.70), 2019 (-2.53) and 2023 (-1.06). The league center alone did nothing (+0.04).

**Test 1, the projection: fails.** It needed 3 better seasons of 4 and a range wholly below zero. It got 2 and a range that reaches +0.07.

| Season | Games | Bias, live | Bias, new | Change in squared error [95%] |
|---|---|---|---|---|
| 2024 | 5,050 | +0.92 | +0.22 | -0.77 [-1.49, -0.08] |
| 2025 | 5,128 | -0.18 | +0.07 | +0.13 [-0.18, +0.46] |
| 2026 | 5,114 | +0.04 | -0.07 | -0.13 [-0.63, +0.44] |
| 2027 | 1,546 | -0.13 | -0.28 | +0.19 [-0.84, +1.15] |
| all | 16,838 | +0.22 | +0.04 | -0.21 [-0.51, +0.07] |

Bias is actual minus projected points. The average miss didn't change (13.19).

**Test 2, the bet: fails.** Expected ROI at the close, old total → new total:

| Rule | 2026 | 2027 | Bets changed |
|---|---|---|---|
| `edge-total-open` | +3.36% → +3.41% | +0.34% → +0.40% (range includes zero) | 9 of about 930 |
| `edge-luck-total-open` | +6.10% → +6.07% | +1.82% → +1.93% | 12 of about 490 |

Neither rule clears both conditions (a range above zero, and better than the old total, in each season).

**Why it's different from the NBA:** there was little to fix. The NBA total ran 3.8 points low over its test seasons; the college total was off by 0.2, and
by more than 0.2 in only one season of four. The opener bets are also scaled to each slate's lines first, which removes most of a league-wide miss anyway.

**Verdict:** dead. The model, the rules and the paper book are unchanged. A season that starts like 2024 (almost a point low) would be the only reason to look again.

**Hand-off:** none.
