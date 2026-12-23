# Boosted parlays: does the profit hold up on real results?

**Hypothesis:** the claim in [parlay mechanics](2026-12-23-parlay-mechanics.md) is wrong somewhere. It says parlays lose alone, but one with a 30% profit boost, or a refund on any loss, is worth betting.

**Everything here was made after the first run of that study.** Nothing was registered, and the holdout had been seen. It is a check, not a new test.

**Data:** `python -m lab.studies.parlay_boost_check offers|proof|ranges|favorites|dollars`, written from the raw prices and results without the study's code. Closing moneylines: ESPN's consensus 2018-23,
DraftKings 2026-27 to 2026-12-21. Every ticket a day allows, legs from -150 to +150 unless said, each from a different game. Tickets are counted as those sharing no leg. Ranges are 95%, whole days resampled.

## The offers, on real results

| Offer | Claimed | All seasons | DraftKings alone | From prices alone |
|---|---|---|---|---|
| 30%, 3 legs, +100 or longer | +9% to +10% | **+11% [+7%, +14%]**, 2,919 tickets | **+13% [+7%, +19%]**, 642 | +10.5% (at least +9.6%) |
| 50%, 3 legs, +400 or longer | +24% to +25% | +26% [+22%, +30%], 2,919 | +29% [+22%, +36%], 642 | +25.5% (at least +24.1%) |
| 50%, one +200 to +299 leg | +23% | +24% [+18%, +29%], 5,501 | +27% [+15%, +39%], 1,124 | no such figure |
| Refund on any loss, 3 legs, +400, bonus bet at 64% | +42% to +45% | +45% [+42%, +47%], 2,919 | +46% [+42%, +51%], 642 | +43.7% (at least +42.0%) |

Every claimed figure is inside what happened, on all seasons and at DraftKings alone. The 30% boost made +11% in 2026 [+5%, +19%] (464 tickets) and +17% in 2027 [+5%, +31%] (178). Counting every day
the same, as a once-a-day offer would, gives +12% [+6%, +19%] over all seasons.

**From prices alone** needs no guess about who should win. Draw each leg's side at random, with the chance its price implies. The leg then returns 1 / (1 + the book's cut) on average, whoever wins.
Across 1,459 DraftKings games with both sides from -150 to +150 the cut is 4.4%, so the boost's worth follows. "At least" is the case where every favorite wins.
It still assumes games are independent (tested in the mechanics finding), that the boost is paid in full, and DraftKings' prices.

The first check on real results gave +14% over all seasons and +16% at DraftKings. It kept one side of each game by a single coin. Sixty different coins give +8% to +14%, and +4% to +17% at DraftKings.
This check counts both sides, which takes the coin out.

## The favorites that lost

DraftKings favorites of -150 to -110 returned -9.7% (1,433 legs, give or take 4.6). They won 50.7% where the prices said 53.8%. The underdogs in the same games returned +2.2%. Most of it is this season:
-18.1% in 2027 (392) against -6.5% in 2026 (1,041).

- **Data problem? None found.** The closing price predicts winners better than the opener. The moneyline is out of line with its spread in 31 of 5,168 games. Dropping flagged lines leaves -9.4%. The logged closing
  spread matches the desk's own last pre-game spread in 25 of 31 games and is within a point in 29.
- **Luck? Not settled.** Of 24 price and season groups, luck alone makes one look this bad 3% of the time. But the same band did better than its underdogs in 2018-23 (-2.5% on 5,063 legs), so it is
  not a lasting habit of the market.

Three of them with a 30% boost returned -5% [-20%, +11%] on 436 tickets; three underdogs of +100 to +150 returned +32% [+10%, +57%] on 522. So the claim is safe only for a ticket that does not lean to one side. If favorites
are overpriced, their underdogs are underpriced by about as much, and a random draw of sides doesn't care. **Do not build it from favorites only.** Nor from underdogs only: that would be chasing this result.

## Which legs, how many

- **Range:** none of 8 tried stands out. With a 30% boost the best on 2018-21 (-150 to -100, +15%) made +8% later, less than the plain range's +10%. -150 to +150 is supported by the prices, not by winning a search.
- **Can the ticket be built?** Three games with both sides from -150 to +150 came on 140 of 177 college days. From -200 to +200 it is 150 days, and 30% on 3 legs is still worth +10.4% (at least +9.0%).
- **One leg beats three when the offer allows it.** A 30% boost on one near-even leg is worth +9.4% (at least +8.4%), about the same as on three, with far smaller swings. 50% on one is worth +18.5%.
- **Prices matter more than legs.** Add the two sides' implied chances. At 104.5% a 30% boost on 3 legs is worth +10%; at 106%, +5%; at 107%, +2%; at 108% it loses. A 50% boost still makes +13% at 108%.

## The bonus bet

Spent on one +200 to +299 leg, a bonus bet really kept 65% of its size [62%, 67%] on 5,501 legs, and 66% [60%, 72%] at DraftKings (1,124). The 64% is right. It still loses about 7 times in 10. Spent on a near-even leg it keeps about 45%, and the refund offer is then worth +27.2%.

## In dollars

One offer a day, sides drawn at random, at DraftKings' prices. "Behind" is the same at any stake. The swing is the middle 90% after 100 bets at $25.

| Offer | Wins | 30 bets at $10 / $25 / $50 | Behind after 30 | After 100 | Swing |
|---|---|---|---|---|---|
| 30%, 3 legs | 13% | +$31 / +$78 / +$157 | 45% | 37% | -$898 to +$1,519 |
| 50%, 3 legs, +400 | 13% | +$76 / +$191 / +$382 | 37% | 23% | -$672 to +$2,057 |
| 30%, one near-even leg | 50% | +$28 / +$71 / +$141 | 32% | 20% | -$212 to +$690 |
| 50%, one near-even leg | 50% | +$56 / +$139 / +$278 | 20% | 6% | -$26 to +$950 |
| Refund, 3 legs, +400 | 13% | +$131 / +$328 / +$656 | 15% | 3% | +$159 to +$2,087 |

This is pocket money, and only if the offer comes every day. A quarter of the best stake is about 0.35% of the bankroll on the 30%, 3-leg ticket ($25 needs about $7,000) and 2% on the single leg ($25 needs about $1,300).

## The small print

From search extracts; the pages could not be opened from here. Check the app.

- **Pages say:** FanDuel's December 2026 NBA tokens ([30% on 3+ legs](https://fanduel.com/research/fanduel-nba-promo-30-sgp-profit-boost-for-today-dec-16), [50% at -200 or longer](https://fanduel.com/research/fanduel-nba-promo-50-profit-boost-for-today-dec-18))
  have a maximum stake that is shown only after login. BetMGM's [parlay token](https://sports.betmgm.com/en/blog/promotion-betmgm-any-sport-parlay-boost-token-bm03/) needs 3 legs and +400 and runs out in 24 hours. Caesars boosts only the
  [part of the stake under the cap](https://www.caesars.com/sportsbook-and-casino/ks/betting/profit-boost). Action Network says cashing out at DraftKings [loses the boost](https://www.actionnetwork.com/online-sports-betting/reviews/draftkings/odds-boost).
- **Pages say, on limits:** a FanDuel Massachusetts promotion's terms let it refuse promotions to anyone "based on your wagering patterns". Betting guides say accounts that only use boosts get noticed. No book was found
  saying it limits them for that.
- **We infer:** stake no more than the cap; never cash out; a void leg can drop a ticket under the minimum and cost the token (one FanDuel promotion says a token is not given back on a void bet); the offers may stop for an account that only bets boosts.

**Verdict:** the claim holds for college, on prices and on results, for every offer type checked. The ticket: the fewest legs the offer allows, different games, both sides of each game from -150 to +150 (to 200 if short of games), sides drawn at random by price and not all favorites, the two chances adding to 106% or
less, stake at the offer's cap at most.

**Not checked:** any book's prices but DraftKings'; whether boosted bets get the same price as the main board; real stake caps; how often the owner gets an offer; void and cash-out rules at each book.

**Hand-off:** none.
