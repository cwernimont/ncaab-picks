# Are teams that just entered the AP poll priced too high?

**Hypothesis:** the poll adds nothing the ratings didn't know, but it changes what the public sees, so a newly ranked team is priced too high and one that just dropped out too low (#91).

**Data:** `python -m lab.studies.new_ranked`. The rank ESPN's scoreboard showed beside each team that day, before March 8. Pre-registered in `lab/IDEAS.md`; explore 2016-2021 at the close, other sites' projections (#88) left out.

**Result**

| Explore | Record | |
|---|---|---|
| **Against the newly ranked, on the newly unranked** | **49.8% of 846** | p = 0.56, ROI -4.9% [-11.3%, +1.6%] |
| Against teams that joined | 47.7% of 440 | shown only |
| On teams that left | 52.1% of 401 | shown only |

- By season it runs from 44.1% to 56.4% with no pattern. **The holdout was not opened.**
- The ranks are the right ones: changes show up most on Mondays (48% of games with a ranked team) and fade through the week (20% on Sundays).

**Verdict:** dead at the close.
