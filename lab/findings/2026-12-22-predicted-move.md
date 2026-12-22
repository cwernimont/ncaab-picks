# Betting the predicted line move

**Hypothesis:** the opener rules bet a fixed gap whatever the price, and most of their moves don't pay for the cut.
Predict each game's move from what is known when the opener posts, value it at the real price, and bet only when
that is positive.

**Data:** `python -m lab.studies.predicted_move`. 6,660 replay games of 2026 and 2027 to 2026-12-21, evening information,
DraftKings prices. Ridge regression refit every day on earlier days only, first bet after 400 games (early December 2025).
Pre-registered in `lab/IDEAS.md`. Expected ROI as in [what a line move is worth](2026-12-22-clv-value.md).

**Result**

The move can be predicted: correlation with the real one +0.32 in both markets. A point of the edge model's own
part of the gap (3-point luck, four factors) moves the spread 0.44 points, a point of the efficiency gap 0.16.

| Spreads | Bets | Expected [95%] | 2026 | 2027 | Real |
|---|---|---|---|---|---|
| **predicted worth above 0 (the test)** | 1,119 | +1.6% [+1.0%, +2.2%] | +1.7% [+1.1%, +2.3%] | +1.2% **[-0.3%, +3.0%]** | +1.1% [-3.6%, +6.0%] |
| above 1% | 710 | +2.2% | +2.2% | +2.5% [+0.5%, +5.1%] | +4.4% |
| above 2% | 423 | +3.1% | +3.2% | +2.8% [+0.3%, +6.0%] | +6.8% |
| above 3% | 244 | +4.5% | +4.5% | +4.3% [+0.7%, +7.9%] | +9.4% |
| edge-spread-open, same dates | 517 | +1.8% | +3.5% | -0.1% [-1.3%, +1.3%] | +5.6% |
| edge-luck-spread-open, same dates | 102 | +4.8% | +5.0% | +4.6% [+1.9%, +8.0%] | +19.3% |

| Totals (rough guide: the close failed the fairness test) | Bets | Expected | 2026 | 2027 | Real |
|---|---|---|---|---|---|
| **predicted worth above 0 (the test)** | 1,817 | +2.5% [+1.9%, +3.1%] | +3.2% | -0.3% [-1.5%, +1.1%] | +6.5% [+2.2%, +10.1%] |
| today's four totals rules together | 1,340 | +1.9% [+1.1%, +2.6%] | +2.6% | +0.2% | +4.8% |

- **The test fails** in both markets: 2027 on its own does not clear zero, on spreads by 0.3 points.
- The stricter spread cuts all clear it in both seasons. They were listed as shown, not chosen from, so they are a lead.
- Where the existing rules bet and the model sees no worth, they did badly: spreads -1.1% [-2.3%, +0.2%] on 173 bets, totals
  -1.3% [-2.3%, -0.3%] on 478. That was in the printed table but was not a test either.

**Verdict:** keep watching. By the rule written down first, nothing joins the paper book and no rule changes.
The luck rules remain the best bets. A forward paper test of "predicted worth above 2%" on spreads is the clean way to follow the lead.
