# Does the market remember what it said?

**Hypothesis:** a closing line knows who plays and what changed; our box-score ratings don't. Rate every team from past closing lines alone. When a new
opener disagrees with that number, it should get corrected again.

**Data:** `python -m lab.studies.market_memory`. Settings chosen by error against the next closing line, 2015-2023 (34,989 spreads, 25,878 totals): no opener and no
result was used. Tested on 5,601 opening spreads and 5,638 opening totals of 2026-27, through 2026-12-22, evening-before information. Pre-registered in `lab/IDEAS.md`.

**Result, test A (main): the predicted-move study with the market number added, same games**

| Predicted worth above 0 | Bets | Expected [95%] | 2026 | 2027 | Real | Correlation with the move, 2026 / 2027 |
|---|---|---|---|---|---|---|
| Spreads, without | 1,083 | +1.5% | +1.6% [+1.0%, +2.2%] | +1.1% [-0.2%, +2.4%] | +0.6% [-4.5%, +5.4%] | +0.343 / +0.288 |
| **Spreads, with** | 1,299 | **+2.0% [+1.4%, +2.5%]** | +2.1% [+1.5%, +2.6%] | **+1.5% [+0.3%, +2.9%]** | +2.1% [-2.4%, +6.5%] | +0.358 / +0.317 |
| Totals, without (close failed the fairness test) | 1,720 | +2.3% | +3.1% | -0.5% [-1.6%, +0.7%] | +5.8% | +0.361 / +0.203 |
| Totals, with | 2,074 | +3.2% [+2.7%, +3.7%] | +3.8% | +1.0% [-0.2%, +2.3%] | +4.8% [+1.3%, +8.6%] | +0.424 / +0.219 |

- **Spreads pass:** worth is above zero in both seasons and the prediction is better in both. **Totals help but don't pay:** 2027 misses by 0.2 points.
- An opening spread 3+ points off the market number moves about 0.7 points toward it; a total 5+ points off moves 1.95.

**Test B, betting the close back toward the market number:** fails. Spreads 3+ points off won 52.9% (4,178) through 2021, then 50.5% (2,863), ROI -3.7%, after. Totals failed explore.

**Checks made after the result (not registered, spreads only)**

- No leak: a number rebuilt from scratch out of closes two or more days old matches.
- The gain is mostly in bets **dropped**: the 217 it removes were worth -2.6% [-3.8%, -1.6%]. The 433 it adds are worth +0.8% [+0.0%, +1.6%]. Together +9.4 expected units
  [+4.4, +14.2], of which 2027 is +1.7 [-0.2, +3.5].
- Shuffling the market gaps among a day's games, 12 times: correlation never above +0.328 (real +0.347). But 1 of the 12 also "paid" in both seasons, because the study without the input was
  already close to paying. So passing is weaker evidence than it sounds; the better correlation is the stronger part.

**What to doubt:** real results in 2027 are -5.3% [-15.5%, +5.8%] on 330 bets, inside the noise but not support. Expected profit trusts the closing line. 2026-27 openers had been read by
earlier studies, though never with this input. The best shrinkage was the smallest on the grid, and so was the totals' half-life. The replay scales each slate with all its openers; the live job uses the last slate's scale for the first ones.

**Verdict:** spreads join the paper book on **watch** as `market-move-spread-open` (cut 0, the registered one; fit frozen 2026-12-23). Totals: keep watching. The close: dead.

**Hand-off:** none needed; paper only. The forward test is in `lab/IDEAS.md`.

**Corrected 2026-12-28.** The study read spread closes that were numberFire's or TeamRankings' numbers (5,039 through 2023) ([why that is wrong](2026-12-23-site-lines.md)). Rerun without them, both versions on the same games through 2026-12-27:

| | With the site lines | Without |
|---|---|---|
| Best spread half-life (what the paper rule was given) | 20 days | **40 days**, by 0.013 points |
| Spreads, with the market number | +2.0% [+1.4%, +2.5%] on 1,301 | +2.1% [+1.6%, +2.7%] on 1,343 |
| The same, 2027 only | +1.5% [+0.3%, +2.9%] | +2.0% [+0.8%, +3.3%] |
| Betting the close back, spreads 3+ off, holdout | 50.6%, -3.6% | 50.9%, -3.1% |
| Betting the close back, totals 6+ off | failed explore | passes explore, 51.1% of 1,026 on the holdout, -2.6%: fails |

Totals' settings don't change. **Every verdict stands.** The live paper rules keep the 20-day setting they were frozen with, so their forward test (#89) stays one test.
