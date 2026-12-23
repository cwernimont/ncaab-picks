# Do openers miss more on teams with a new roster?

**Hypothesis:** a rebuilt team is hard to price before anyone has seen it play, so its openers get corrected more (#87, from a University of Idaho study of 2009-2022 read as an abstract).

**Data:** `python -m lab.studies.new_rosters`. Returning minutes = share of last season's minutes by players seen in the team's first five games, from ESPN's player boxes, 2025-2027. DraftKings games in November and December.
Pre-registered in `lab/IDEAS.md`. The middle team brings back about a quarter of its minutes (27% in 2026, 25% in 2027).

**Result: average size of the open-to-close move, in points**

| | Least returning third | Most returning third | Difference [95%] |
|---|---|---|---|
| Spreads 2026 | 1.16 | 1.19 | -0.03 [-0.17, +0.12] |
| Spreads 2027 | 1.26 | 1.31 | -0.04 [-0.19, +0.10] |
| Totals 2026 | 2.17 | 2.04 | +0.13 [-0.06, +0.34] |
| Totals 2027 | 2.12 | 2.15 | -0.02 [-0.18, +0.13] |

- **Fails in both markets.** Nothing changes with the spread and total held fixed. The registered text also promised power ranks held fixed; the script used the total instead, and with no difference to explain it doesn't matter.
- The betting test (back the team with more returning minutes) was not run: it needed this one to pass.

**What to doubt:** 2026 has few lines before December, so the first weeks rest on 2027. Coaching changes were not tested.

**Verdict:** dead. Nothing to wait for in November 2027.
