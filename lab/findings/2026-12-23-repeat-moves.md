# Does DraftKings keep opening the same teams wrong?

**Hypothesis:** if a team's last few openers were all bet the same way, the opener is slow to learn about that team, and the next one is wrong the same way.

**Data:** `python -m lab.studies.repeat_moves`. DraftKings openers of 2026-27 through 2026-12-22, evening-before information. The new input is each team's average open-to-close move over its last 5 games,
added to the predicted-move model that already holds [the market number](2026-12-23-market-memory.md). Pre-registered in `lab/IDEAS.md`, with a stricter bar than that study: it must also *add* units.

**Result**

| Predicted worth above 0 | Bets | Expected [95%] | 2026 | 2027 | Real | Correlation with the move, 2026 / 2027 |
|---|---|---|---|---|---|---|
| Spreads, baseline | 1,292 | +1.9% | +2.1% | +1.4% [+0.1%, +2.9%] | +2.0% | +0.362 / +0.323 |
| **Spreads, with recent moves** | 1,331 | **+2.3% [+1.7%, +2.8%]** | +2.4% | +2.0% [+0.9%, +3.2%] | +1.0% [-3.4%, +6.0%] | +0.382 / +0.343 |
| Totals, baseline (close failed the fairness test) | 2,069 | +3.2% | +3.8% | +1.1% [-0.1%, +2.3%] | +4.9% | +0.429 / +0.218 |
| **Totals, with recent moves** | 2,429 | **+3.4% [+2.8%, +4.0%]** | +4.1% | +1.3% [+0.5%, +2.1%] | **+5.6% [+1.8%, +9.2%]** | +0.472 / +0.262 |

- **Both markets pass all three parts.** Recent moves add +5.5 expected units on spreads [+1.6, +9.5] and +15.2 on totals [+8.2, +22.5].
- On totals the real results agree in both seasons: +5.5% [+1.3%, +9.2%] and +5.8% [-1.2%, +13.2%].

**Checks made after the result (not registered)**

- No leak: an input rebuilt by hand from games two or more days old matches, in both markets.
- It belongs to the teams. Shuffled among a day's games, 6 times each, it added at most +1.3 units on spreads and nothing on totals. The day's league-wide average alone adds nothing either.
- As before, much of the gain is bets dropped: 440 totals worth -1.8% [-2.6%, -0.9%], 221 spreads worth -0.8% [-1.9%, +0.3%]. The 800 totals added are worth only +0.8%, and -0.4% in 2027.

**What to doubt:** real spread results in 2027 are -7.1% [-17.3%, +6.0%]. Most of the totals profit is from 2026. These openers have been read by many studies, and this is one of six run on 2026-12-23
across both desks. It needs the opener within minutes of posting, 60 to 140 bets a week, far more than the card carries.

**Verdict:** both join the paper book on **watch**, `repeat-move-spread-open` and `repeat-move-total-open`, fits frozen 2026-12-23. The live code made the same decision as the frozen fit on all 5,569 spreads and 5,610 totals.

**Hand-off:** the forward read is #89.

**Rerun 2026-12-28** on the corrected market number (see [its correction](2026-12-23-market-memory.md)), games through 2026-12-27: spreads +2.4% [+1.9%, +2.9%] on 1,375, recent moves add +4.7 units [+1.5, +8.3]
(was +5.5 on the same games). Totals are unchanged. Both still pass.
