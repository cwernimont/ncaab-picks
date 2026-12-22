# 2026-12-22 · Does the model's agreement make a rule's bet better?

**Hypothesis:** a rule that ignores the model wins more when the model is on its side. Tests and pass bar were
fixed in `lab/IDEAS.md` (commit fe53123) before any run.

**Data:** `python -m lab.studies.agreement`, 24 model-free rules (one needs opening prices, so it only has 2026-2027 bets). Explore bets each at the
consensus close, 2017-2023 (totals from 2018). Confirm bets them as the paper book does, 2026 and 2027 to 12-21,
openers with evening-before information. The model is fit on earlier seasons only. Break-even is about 52.4%.

## Result: a real gap in college, but it fails the bar we set

| Bets | Explore, agrees | Explore, disagrees | Gap | Confirm, agrees | Confirm, disagrees | Gap |
|---|---|---|---|---|---|---|
| `dk-dog-10-open` | 52.0% (4,342) | 51.5% (2,795) | +0.5, p 0.34 | 55.7% (1,056), +6.1% | 49.6% (657), -5.2% | +6.1, p 0.007 |
| All spreads | 51.6% (11,005) | 49.6% (9,030) | +1.9, p 0.003 | 54.8% (2,577), +3.9% | 51.3% (2,153), -2.0% | +3.5, p 0.009 |
| All totals | 52.2% (10,822) | 50.0% (10,630) | +2.2, p 0.001 | 54.8% (2,875), +4.6% | 51.1% (2,673), -2.3% | +3.8, p 0.003 |

- **The gap repeats** for spreads and totals. Resampling whole days gives +0.4 to +3.5 and +0.8 to +3.6 points on
  explore, +0.4 to +6.8 and +1.4 to +6.1 on confirm.
- **The bar still fails.** It asked the agree side to beat break-even on both sets. At the 2017-2023 close it
  did not in any of the three tests. Explore was at the close because no older openers exist, and closes are harder
  to beat, but that was known when the bar was set.
- **`dk-dog-10-open` alone is weaker evidence.** Its gap shows up only in 2026-2027, and the rule was found on 2026.
  Even so, all of its 2026-2027 profit came from bets the model supported.

After the fact, not part of the test: betting the model's side of *every* game won 51.7% of spreads and 52.6% of
totals in 2026-2027, less than the agree column. So rule and model together did better than either alone. Agreement by
3+ points did best on confirm (spreads 61.1% of 455, totals 57.6% of 851), but on explore only totals showed that
(54.6% of 2,609; spreads 51.4%).

**Verdict:** not a filter yet. A good lead for openers, to be settled by new bets.

## What changes

- **Today** keeps "Model agrees by N" as information, says what this study found, and no longer ranks picks by it.
- **The paper ledger** records `model_edge`, the model's view when each bet is posted. No rule reads it.
- **Forward test**, fixed now: `python -m lab.studies.agreement forward`, read once each market has 200+ graded
  bets on both sides. Agreement becomes a proposed filter if the agree side beats
  its break-even and the gap is above zero at one-sided p < 0.05. Any change to a candidate rule waits for that.
