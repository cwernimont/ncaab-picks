# Can we pick the legs that make a moneyline parlay pay?

**Hypothesis:** a parlay multiplies what its legs are worth, so it pays only if we can find moneylines worth more than their price. Five ways of picking them
were tested (test B of "Moneyline parlays" in `lab/IDEAS.md`). Expected before the run: all five fail.

**Data:** `python -m lab.studies.parlay_picks`. 30,947 games with closing moneylines: ESPN's consensus 2018-2023, DraftKings 2026 and 2027 to 2026-12-21 (6,498 with openers).
Another 621 were dropped because their lines contradict each other. Explore is 2018-2021, holdout is 2022, 2023, 2026, 2027. Rule 4 needs openers, so it uses 2026, then 2027.
The rules were written in the script before any return was computed. Every projection and curve comes from earlier seasons only.
Ranges are 95%, whole days resampled. "Wide" ranges are 99.4%, because eight things were looked at (five rules, three opener versions).
"Fair" is the closing price with the cut taken out. "Worth" is expected profit per unit against the fair closing chance.

## Result: all five fail

To pass, a rule's holdout return on single legs had to be above zero over its whole wide range, and above zero on average at DraftKings alone.

| Rule (the setting explore chose) | Explore legs, return | Holdout legs, days | Won / fair | Holdout return, single legs | Wide | DraftKings alone |
|---|---|---|---|---|---|---|
| 1. Our win chance beats the price (0%+) | 8,091, -5.1% [-7.6%, -2.5%] | 9,532, 402 | 49.7% / 49.6% | **-6.2% [-8.4%, -3.9%]** | [-9.3%, -3.1%] | -6.0% (3,806) |
| 2. Favorites -150 to -500 we like 2+ points more | 713, -4.7% [-9.0%, -0.6%] | 862, 303 | 72.0% / 70.2% | **+0.2% [-4.0%, +4.5%]** | [-5.4%, +6.2%] | -3.0% (362) |
| 3. Consensus beats other providers by 2%+ | 455, -14.9% [-24.9%, -4.4%] | 183, 110 | 41.0% / 41.4% | **-14.6% [-30.4%, +1.6%]** | [-36.0%, +7.5%] | none |
| 4. Opener we expect to shorten 2+ points | 546, +4.5% [-2.8%, +11.4%] | 160, 34 | 60.6% / 61.1% | **+2.3% [-9.4%, +16.7%]** | [-13.6%, +23.5%] | +2.3% (160) |
| 5. March favorites -200 to -1000, neutral floor | 483, +0.2% [-5.8%, +5.4%] | 464, 71 | 77.8% / 74.9% | **+1.6% [-3.3%, +6.2%]** | [-5.0%, +7.9%] | -4.0% (166) |

Rules 3 and 4 have under 300 holdout legs, so their returns are noise either way.
Rule 5 kept one of four situations. The other three lost on explore: conference home favorites -2.5% (2,957), November home favorites -1000 or
shorter -0.2% (643), favorites coming off an upset loss -1.9% (962).

**Our model doesn't beat the closing moneyline.** Rule 1's legs won almost exactly as often as the close said, over 9,532 legs. What it lost is the cut.

**Are they just price bands?** Yes, as far as this can show. Every rule's return minus the return of all legs at the same prices has a range that includes zero:

| Rule | All legs at the same prices | The rule minus that |
|---|---|---|
| 1 | -7.2% | +1.1% [-1.0%, +3.2%] |
| 2 | -2.7% | +2.9% [-1.2%, +7.1%] |
| 3 | -9.2% | -5.4% [-21.0%, +10.3%] |
| 4 | -5.3% | +7.7% [-4.1%, +22.3%] |
| 5 | -2.1% | +3.7% [-0.9%, +8.1%] |

## What stacking them did (holdout)

| Rule | 1 leg | 2 legs | 3 legs | 4 legs | 6 legs |
|---|---|---|---|---|---|
| 1 | -6.2% | -12.9% [-16.9%, -8.6%] | -19.5% [-25.3%, -13.2%] | -26.2% [-33.7%, -18.1%] | -40.1% [-50.8%, -26.7%] |
| 2 | +0.2% | -1.3% [-11.0%, +8.4%] | +0.9% [-16.5%, +19.4%] | -14.0% [-41.7%, +16.0%] | +7.0% [-64.0%, +96.2%], 39 tickets |
| 3 | -14.6% | -19.9% [-59.4%, +27.0%] | -85.6%, 19 tickets | lost all 4 | none |
| 4 | +2.3% | -0.4% [-24.4%, +31.4%] | +14.3% [-37.5%, +94.0%] | -58.2%, 24 tickets | -76.1%, 13 tickets |
| 5 | +1.6% | +3.3% [-7.0%, +13.5%] | +0.8% [-15.1%, +17.1%] | +9.2% [-14.2%, +34.6%] | +6.0% [-34.2%, +53.5%], 51 tickets |

Stacking did what the arithmetic says. Losing legs lose faster with each one added. Legs near zero stay near zero, and the range around them grows until nothing can be read from it.

## The openers

Rules 1, 2 and 5 were also priced at DraftKings' opener with evening-before information. None has a return clear of zero on the good side:

| Rule at the open | Legs | Real return | Worth at the close | Worth halfway to the close |
|---|---|---|---|---|
| 1 | 3,751 | -3.6% [-7.2%, -0.1%] | -3.2% [-3.7%, -2.8%] | -4.7% |
| 2 | 355 | -7.2% [-14.0%, -0.6%] | +0.3% [-0.4%, +1.0%] | -1.1% |
| 4, 2027 only | 160 | +2.3% [-9.4%, +16.7%] | +1.3% [-0.5%, +3.3%] | -1.3% [-2.2%, -0.4%] |
| 5 | 151 | +2.0% [-5.5%, +8.6%] | -0.6% [-1.6%, +0.3%] | -1.4% |

**Rule 4 is the best lead, and it is small.** Its legs were worth +1.3% [+0.6%, +1.9%] in 2026, the season its setting was chosen on, and +1.3% [-0.5%, +3.3%] in 2027.
The model does predict opening moneylines (correlation +0.39 in 2026), but the cut eats nearly all of it.

**Was the price really there?** Probably not for a parlay. We have no history of moneyline quotes, only ESPN's first and last. For spreads and totals, 28% of opening
numbers had moved within an hour and 5% still had the same number and price at 10:07 AM (`2026-12-22-honest-opener.md`). A ticket needs every leg's opener at once. If moneylines
move like that and separately, two legs are both still there after an hour 52% of the time, four legs 27%.

## Checks made after the first run

They size the leads and can't turn a fail into a pass.
- **Rule 4, how late is too late:** over both seasons (706 legs) it is worth +1.3% at the opener, +0.8% a tenth of the way to the close, 0.0% a quarter of the way, and -1.2% halfway.
- **Rule 4 in results:** its 706 legs won 0.5 points less often than the close said [-3.7, +2.8]. Results neither support nor rule out the +1.3%.
- **Rule 5 by luck:** if every closing price were fair, 464 such legs would do this well 7.6% of the time, and one of five such rules would do it about one time in three. Its seasons are
  +6.6%, +7.2%, -16.3%, -6.3%, +1.9%, +7.6%, and -4.0% at DraftKings, +0.9% [-2.9%, +4.5%] over all 947 legs.
- **Rule 2 by luck:** 11.5% of the time.

## What this does not show

- The consensus is an average, not a counter anyone could bet at.
- The edge model's form was designed on 2017-2023 and 2026 results, so rules 1 and 2 got a slightly friendly test. They failed anyway.
- A small edge can't be ruled out for rules 2, 4 and 5: their ranges reach +4.5%, +16.7% and +6.2%.
- Rule 4 has one season of holdout, 34 days of it.

**Verdict:** dead for rules 1 and 3, and for closing moneylines picked by our model. Nothing here is worth stacking. Rule 4 is worth another look after the 2027 season with the same
setting, as single bets. It needs 300+ legs, worth above zero over its whole range, and a record of how long opening moneylines last.

**Hand-off:** none. To judge rule 4, Data would have to save moneylines in each quote; that is not worth it for +1.3% alone.

**Rerun 2026-12-28** (#110), games through 2026-12-27: explore is identical, no holdout return moves by more than 0.8 points, and all five still fail.
