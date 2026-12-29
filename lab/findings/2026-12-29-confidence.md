# Drop the weak rules, and a record for the bets we trust most
**Hypothesis:** the record is mediocre because most bets come from rules our own replay already says can't cover DraftKings' cut. Stop those, and keep a separate record of the bets we expect to pay.
**Data:** the published replay for the drop rule. For higher confidence, 4,705 spreads and 5,166 totals at DraftKings' opener, 2026 and 2027 through 2026-12-23, each day predicted from earlier days only. Expected return is what the bet was worth if the closing line is fair. Registered in `lab/IDEAS.md` before any run; one run (rerun once to save the numbers for the site, same result).

**What dragged the live record:** 269 different bets made on time stand at 144-125, +5.7 units (corrected later that day to 143-126, +3.9: 12 of them had been graded on the wrong team's score, [evaluator](2026-12-29-evaluator.md)), but against the closing line each was worth -3.5%. So the profit so far is luck. Most of the volume came from rules the replay puts at -2.5% to -5.5% a bet.

**1. Rules dropped (17), by the rule written beforehand**
- Line moves that don't cover the cut over 100+ replay bets (16): `neutral-dog-open`, `ats-skid-dog`, `lopsided-open-juice`, `shade-agree-spread`, `dk-dog-10-open`, `ats-contrarian`, `nec-home-under`, `road-form-slump`, `road-over-homestand`, `tpr-gap-under`, `ppg-tpr-under`, `road-assist-under`, `ft-tech-under`, `wild-blend-open`, `edge-spread-first`, `edge-total-first`.
- Bets near the close with no profit in past seasons (1): `rubric-no-shoot-disagree`.
- They post nothing new. Their past bets stay in the full record. 21 rules keep betting, four of them forward tests with no replay to judge.

**2. Higher confidence: predicted return above 2% after the cut**

| Bets at the opener | n | Expected return | 2026 | 2027 | Real return |
|---|---|---|---|---|---|
| Spreads above 2% | 664 | +4.4% [+3.7%, +5.0%] | +4.3% [+3.7%, +4.9%] | +4.6% [+2.8%, +6.5%] | +4.1% [-2.9%, +11.2%] |
| Spreads 0 to 2% | 711 | +0.6% [0.0%, +1.2%] | +0.6% | +0.5% | +0.5% |
| Spreads below 0 | 3,330 | -2.8% [-3.1%, -2.5%] | -2.8% | -2.9% | -4.6% |
| Totals above 2% | 1,548 | +5.2% [+4.6%, +5.8%] | +5.9% [+5.3%, +6.5%] | +2.9% [+1.9%, +4.1%] | +6.3% [+1.3%, +11.0%] |
| Totals 0 to 2% | 882 | +0.2% [-0.6%, +0.9%] | +0.7% | -1.1% | +4.4% |
| Totals below 0 | 2,736 | -2.5% [-2.8%, -2.1%] | -2.3% | -2.7% | -0.7% |

- Both markets **pass** all three bars: they pay in both seasons, they beat the 0 to 2% bets by +3.8% [+3.0%, +4.6%] on spreads and +5.0% [+4.2%, +5.8%] on totals, and they really made money.
- The card's two luck rules don't add bets: the ones the 2% cut misses were worth +1.0% [-2.2%, +3.9%] on spreads and +0.9% [-0.9%, +2.7%] on totals. The card itself doesn't change.

**How far to trust it**
- It is a look back at openers many studies have used, and the prediction behind it was built on them. Expect less live.
- The totals close failed our fairness test (`2026-12-22-clv-value.md`), so "expected" is a rough guide there. Totals also fell from +5.9% to +2.9% in 2027.
- The replay counts every opener in the box. Live we lose some: bets made off a half-posted slate were worth about half a point less (`2026-12-28-part-slate.md`), and an opener can move before we write it.
- What to expect: about +2% to +5% a bet if it holds. At that size 100 bets can easily lose money, so the closing line will tell us before the win count does.

**Verdict:** weak rules dropped. Higher confidence is its own live paper record from 2026-12-29, starting at 0-0 (`Paper.confident`, `CONFIDENT_RULES`, `CONFIDENT_CUT`). Read at 60 and 120 bets with #78. A new cut or a new fit starts a new record.
**Side effect:** the agreement test (#80) counted bets from rules dropped here. From 2026-12-29 their bets come from the replay instead, decided before anyone read that test.
**Hand-off:** #145
