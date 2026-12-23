# How far can an opener slip before the bet isn't worth it?

**Question:** a phone alert reaches the owner after DraftKings has had time to move. What is the worst number and price still worth taking? (#44)
This is not a search for an edge. It reprices the replay's own candidate bets, so it was not pre-registered and can't promote anything.

**Data:** `python -m lab.studies.alert_limits`. Opener bets of the six candidate rules, 2026 and 2027 to 2026-12-21, evening-before information. Each is valued at the
close (`markets.value_at_close`) as if placed at a worse number, or at a dearer price. 95% ranges, whole days resampled.

**Result**, expected ROI, both seasons together:

| Rule | Bets | As posted | Half a point worse | 10 cents dearer |
|---|---|---|---|---|
| **edge-luck-spread-open** | 120 | +4.5% [+2.8%, +6.0%] | **+1.3%** [-0.4%, +2.8%] | **+0.4%** [-1.2%, +1.8%] |
| edge-luck-total-open | 488 | +5.1% [+4.0%, +6.2%] | +3.0%, but -0.3% in 2027 | +1.0%, but -2.2% in 2027 |
| edge-total-open | 929 | +2.4% [+1.4%, +3.4%] | +0.2%, but -1.8% in 2027 | -1.7% |
| edge-spread-open | 643 | +1.2% [+0.3%, +2.1%] | -2.0% | -2.8% |
| model-under-open-3 | 851 | +1.2% [+0.3%, +2.0%] | -1.0% | -2.8% |
| shade-agree-total-open | 590 | +1.0% [+0.0%, +1.9%] | -1.0% | -2.8% |

- Half a point costs 2 to 3 points of expected return, and 10 cents about 4. A full point worse is a losing bet for every rule but one, and that one lost in 2027.
- **The cut used:** a slip is allowed only if the average stays above zero in 2026 and in 2027. Only `edge-luck-spread-open` passes, for half a point **or** 10 cents, not both.
  Its ranges include zero, so a slipped bet is roughly break-even: the alert says how far is still acceptable, not how far is good.

**How soon do numbers move?** From our own quotes, December 21 to 23 (264 college and 66 NBA opening numbers, read every 10 to 15 minutes): 6% to 8% had moved within
10 minutes, 14% within 20, 26% to 30% within an hour, and 43% to 47% within two.

**How fast is an alert?** The desk's pass takes 2 to 5 seconds. The send job, rehearsed six times without a phone's code, took 17 to 39 seconds from the price being seen (median 21).
The rest was waiting for our next look: up to 10 minutes in the evening and 15 otherwise.

**Verdict:** adopted in the alerts. `shadow.Rule.slip` holds the limit, and every other rule says "only at this number or better". The desk now looks every
3 minutes from 3 PM to 2 AM ET, which covers nearly every first quote we have recorded. `quant alerts --speed` measures real alerts against the goal (95% within 2 minutes).
College only: NBA rules allow no slip until tested on NBA games.

**Hand-off:** none.
