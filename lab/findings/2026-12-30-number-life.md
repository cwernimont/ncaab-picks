# How long does an ordinary opening number last?
**Question:** some bets post minutes after their price was first seen. What do those minutes cost? (#165) A count, not a search for an edge: no bet, result or closing line was read.
Registered in `lab/IDEAS.md` before the run. `python -m lab.studies.number_life`, then `python -m lab.studies.feed_clock`.

**Data:** 206 opening spreads and totals first seen between 3 PM and 2 AM ET, on 4 evenings from 2026-12-23. Games with a higher-confidence bet left out: 5 (#149 reads those). 95% ranges, whole days resampled; 4 evenings make them rough.

**Result:** still at the same number, by minutes since we first saw it.

| Minutes | Spreads and totals | Spreads | Totals | Number and price |
|---|---|---|---|---|
| 5 | 100% | 100% | 100% | 100% |
| 10 | 96.6% [94%, 100%] | 97.1% | 96.1% | 95.6% |
| 15 | 85.9% [80%, 100%] | 91.3% | 80.6% | 76.2% |
| 30 | 79.6% [74%, 96%] | 86.4% | 72.8% | 65.5% |
| 60 | 71.4% [64%, 89%] | 81.6% | 61.2% | 53.4% |
| 120 | 57.3% [52%, 75%] | 67.0% | 47.6% | 34.5% |

**The first two rows are not real.** Exactly 100% at 5 minutes looked wrong, so the feed was checked, after the fact:
- **ESPN refreshes each game's DraftKings price about every 15 minutes.** 86% of 760 price changes came within a minute of a multiple of 15 minutes after the change before (20% if it refreshed all the time; NBA: 83%). Only 19 came sooner than 14 minutes.
- So "still there after 10 minutes" mostly means ESPN hasn't looked again. The first honest row is 15 minutes, one refresh.
- **DraftKings can move before we see anything.** The first number we saw was already not its opening number for 7 of 108 spreads and 13 of 108 totals, 9% together. Our bets are recorded at the number we saw, so the record is honest.

ESPN's separate odds service keeps its own copy. Reading both would save only 2.4 minutes, 1.3 on openers, so we don't (`2026-12-30-price-lag.md`).

**What it means**
- Looking every 3 minutes catches ESPN's refresh soon after it happens. It can't show a price newer than ESPN's, which is up to about 15 minutes old. Looking more often gains nothing.
- An alert that leaves within 2 minutes of *our* seeing a price can still name a number DraftKings has left. Only a look at DraftKings itself can tell.

**Verdict:** the registered cut (90% at 10 minutes) is met, so nothing changes, but it is met by a feed that couldn't have failed it. Nobody should read it as "you have 10 minutes".

**Hand-off:** none open. A second ESPN page was tried and isn't worth it (#170). The site now says prices can be 15 minutes behind, and the limit is noted with the alert goal (NCAAB desk's #44).
