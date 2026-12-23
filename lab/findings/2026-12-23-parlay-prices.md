# Parlays by price: is there a range worth stacking?

**Hypothesis:** some moneyline prices may be too long. If a leg in one price range pays, a parlay of several pays more; if it loses, the parlay loses more. Test A of
the parlay study, registered in `lab/IDEAS.md` before any result was seen.

**Data:** `python -m lab.studies.parlay_prices` (`check`, then no argument, `holdout`, `context`, `after`). Closing moneylines from ESPN's game summaries: 14,502 explore games
(2018-2021) and 17,066 holdout games (2022, 2023, 2026 and 2027 to 2026-12-21). DraftKings is 6,593 of the holdout. The rest is ESPN's consensus, an average no one could
bet at. Returns are the average of every ticket a day allows, one side a game. When both sides of a game fall in one band, a coin fixed by the game id keeps one.
Ranges are 95%, whole days resampled. "Expected" uses the closing price with the cut taken out.

## Result

**Explore picked the two shortest-priced bands** out of 12: -1000 or shorter (+0.0%, 2,395 legs) and -999 to -500 (-1.2%, 1,820 legs). The best price range in college only broke even.

**The holdout, single legs: both fail.**

| Band | Holdout | DraftKings alone | Expected |
|---|---|---|---|
| -1000 or shorter | -0.7% [-1.5%, +0.1%], 2,952 legs | +0.2% [-0.9%, +1.2%], 1,262 legs | -0.8% |
| -999 to -500 | **-2.5% [-4.2%, -0.9%]**, 2,114 legs | **-3.8% [-7.0%, -0.6%]**, 750 legs | -1.5% |

A pass needed the whole holdout range above zero, and DraftKings above zero.

**Stacked** (tickets that share no leg; the return averages every ticket the day allows):

| Legs | -1000 or shorter: cashed | Return | Tickets | -999 to -500: cashed | Return | Tickets |
|---|---|---|---|---|---|---|
| 1 | 94.8% | -0.7% [-1.5%, +0.1%] | 2,952 | 84.9% | -2.5% [-4.2%, -0.9%] | 2,114 |
| 2 | 90.0% | -1.4% [-3.1%, +0.1%] | 1,377 | 71.9% | -5.2% [-8.6%, -1.8%] | 950 |
| 3 | 85.6% | -2.0% [-4.5%, +0.4%] | 854 | 61.2% | -7.3% [-12.6%, -1.7%] | 573 |
| 4 | 81.1% | -2.9% [-6.2%, +0.5%] | 589 | 51.6% | -10.3% [-17.6%, -2.8%] | 381 |
| 5 | 77.2% | -3.5% [-8.0%, +0.9%] | 431 | 44.3% | -11.6% [-21.6%, -1.7%] | 268 |
| 6 | 73.1% | -4.7% [-10.1%, +0.9%] | 336 | 37.1% | -15.4% [-28.3%, -1.8%] | 200 |
| 8 | 64.8% | -8.1% [-15.8%, +0.1%] | 213 | 25.8% | -22.4% [-42.9%, -0.3%] | 106 |
| 10 | 58.7% | -10.4% [-20.3%, +0.4%] | 142 | 18.0% | -29.5% [-58.2%, +4.7%] | 56 |

Every row is the same effect compounded, not a new finding. A leg that loses a little loses more with every leg added. That is the owner's idea working in reverse.

## Context, not a test

All 12 bands on the holdout, single legs (only the first two were picked in advance):

| Band | Legs | Return | Band | Legs | Return |
|---|---|---|---|---|---|
| -1000 or shorter | 2,952 | -0.7% | -109 to +109 | 1,770 | -1.2% |
| -999 to -500 | 2,114 | **-2.5%** | +110 to +149 | 3,359 | **-4.2%** |
| -499 to -300 | 2,677 | -1.2% | +150 to +199 | 2,647 | -4.8% |
| -299 to -200 | 3,022 | **-2.9%** | +200 to +299 | 2,961 | **-10.7%** |
| -199 to -150 | 2,752 | **-3.8%** | +300 to +499 | 2,438 | **-15.4%** |
| -149 to -110 | 3,549 | **-5.3%** | +500 or longer | 3,833 | **-37.4%** |

Bold: the whole range is below zero. No band made money. The closing prices say to expect 0.2 bands of 12 ahead by luck.

**The great-looking tickets are luck.** Of the 96 band and leg cells, 8 were ahead in explore and 6 in the holdout, against 7 and 6 by luck. None was ahead in both. Explore's best were
+48% (10 legs at -149 to -110) and +47% (4 legs at +500 or longer); a best cell that good turns up by luck 63% of the time. The same two lost 15.5% and 92.3% in the holdout.

**Longshots are the clearest loser.** Every underdog at +110 or longer lost 16.1% a leg [-18.1%, -14.2%] over all seasons (28,223 legs), against 2.5% for favorites at -110 or shorter
(31,549). At +500 or longer it is 40%, and two of them stacked lose about 60%.

## Checks

- The vig-free chances are good: favorites were said to win 72.6% and won 72.7% in explore and 72.3% in the holdout, with no price group off by more than 2.1 points.
  At DraftKings alone they won 1.6 points less than said (71.3% against 72.9%, 6,567 games), so favorites there did a little worse than "expected".
- Prices sit on the right team: with a spread of 1.5 or more, the moneyline and the spread name different favorites (or the moneyline is dead even) in 89 of 31,568 games, none with a spread of 4 or
  more. (Old consensus spreads were fixed with the moneyline, so this proves less before 2026.) No ties, repeated games or impossible prices.
- The cut is 3.8% to 4.8% every season. 176 pairs adding to less than 100% or more than 115% were thrown out, all consensus.
- Missing games: 3,507 games of 2019 and 390 of 2022 have no usable moneyline, and DraftKings starts 2025-11-24. In the other seasons the games without a price lean to mismatches the book
  may never have priced (in 2027, 99% of them have spreads of 20 or more).
- **Made after the NBA desk's first run:** splitting the cut evenly instead of taking more off the underdog predicts college winners worse, in both halves. The registered way stands.

**Verdict:** dead. No price range made money, so no number of legs does either. The least bad is -1000 or shorter, which cost 0.4% a leg over all seasons [-1.0%, +0.2%] (5,347 legs) and about
10% as a 10-leg ticket in the holdout.

**Hand-off:** none.
