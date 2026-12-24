# When two teams meet again, does the opener lean on the first game?

**Hypothesis:** the first meeting left a closing line and one noisy score. If DraftKings opens the rematch too close to the score, the line should come back (#90).

**Data:** `python -m lab.studies.rematch_opener`. 2026 openers, 1,573 rematches, evening-before information. Two inputs added to the [repeat-moves model](2026-12-23-repeat-moves.md): the first meeting's close moved to today's floor
(a home court is 3.07 points, from 7,169 home-and-home pairs of 2016-2023 closes), and how far its result beat that close. Pre-registered in `lab/IDEAS.md` in two halves; 2027 only if 2026 passes.

**Result**

| Predicted worth above 0, rematches | Bets | Expected [95%] | Correlation with the move |
|---|---|---|---|
| Repeat-moves model | 408 | +2.8% [+2.1%, +3.5%] | +0.388 |
| With the first meeting | 392 | +2.7% [+1.8%, +3.3%] | +0.260 |

- **It takes units away:** -1.1 [-2.4, -0.1].
- By the end of the season a point of surprise in the first game moves the rematch line by 0.002. DraftKings does not lean on the old score.
- Part of the drop in correlation is the design: early in the season there are few rematches to fit two more inputs on. That is a reason not to add them, not a reason to try again.

**Verdict:** dead. 2027's rematches will not be read, so there is nothing to wait for in March.
