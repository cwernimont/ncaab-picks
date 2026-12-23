# Moneylines: the same bet at a better price?

**Hypothesis:** DraftKings may set its opening moneylines with less care than its spreads. Then a spread rule's side could be better value as a
moneyline (test A), or an opening moneyline that disagrees with its own spread could be wrong (test B). (#47)

**Data:** `python -m lab.studies.moneylines`. ESPN's summaries gave opening and closing moneylines for 6,613 of 6,929 DraftKings games, 2026 and 2027 to
2026-12-21. 6,057 are in the opener replay (evening-before information). Sides priced -500 to +500 at the opener. Registered in `lab/IDEAS.md` before any price
was fetched. "Worth" is expected profit per unit at the opening price, using the closing moneyline with the cut taken out. Ranges are 95%, whole days resampled.

## Result

**The yardstick holds.** Sides whose moneyline shortened won 0.3 points less often than the close said [-1.6, +1.0] (4,215 sides).

**Test A, the same side as a moneyline: fails.** The spread is worth more for both rules.

| Rule | Bets | Spread worth | Moneyline worth | Difference |
|---|---|---|---|---|
| `edge-luck-spread-open` | 90 | +4.5% [+2.4%, +6.5%] | -0.2% [-2.6%, +1.9%] | **-4.7% [-6.3%, -3.0%]** |
| `edge-spread-open` | 482 | +1.4% [+0.4%, +2.4%] | -1.5% [-2.7%, -0.2%] | **-2.9% [-3.7%, -2.1%]** |

The seven other spread rules with bets here also do worse as moneylines, by 1.7% to 18.7%.

**Test B, moneylines their own spread calls too long: fails.** 1,335 bets were worth -1.3% [-1.7%, -0.8%], and -2.7% [-3.6%, -1.9%] in 2027.
The disagreements are the curve's error (1.6 points of win chance on average), not DraftKings'.

**Any opening moneyline, picked blind:** favorites -2.6%, underdogs -9.3%. The cut sits mostly on the underdog, which is the side our rules usually take
(58 of the 90 luck bets).

## A check made after the first run

The registered method takes more of the cut from the underdog. Closing underdogs then won about 2 points more often than it said, so it may be too hard on them, and
on test A. `moneylines even` splits the cut evenly instead, the kindest reasonable choice. The verdict doesn't change: moneyline minus spread is -2.7% [-4.3%, -1.2%]
for the luck rule and -1.5% [-2.2%, -0.7%] for the edge rule, and test B stays at -1.6% [-2.2%, -1.1%].

**Don't be fooled by the record.** The luck rule's 90 sides paid +45.3% as moneylines [+15.8%, +76.6%] against +16.2% as spreads. They won 51 games where the
close expected 40. That is one lucky-looking run on 90 bets, nearly all of it in 2026 (+66.5%, then +6.9% in 2027). If those sides really are better than the
close says, the spread bets we already track will show it too.

**Verdict:** dead. Bet the spread, not the moneyline. No moneyline columns, grading or rules are added; ESPN keeps these prices, so the study can be rerun.
College only: the NBA desk's moneylines are untested.

**Hand-off:** none.
