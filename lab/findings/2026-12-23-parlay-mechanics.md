# Parlays: do legs win together, and what does a ticket cost?

**Hypothesis:** stacking moneylines can pay if a day's favorites win together more often than the book's multiplication assumes (test C), or if the book adds a boost.
Registered in `lab/IDEAS.md` before any result was seen.

**Data:** `python -m lab.studies.parlay_mechanics together|cost|boosts|swings`. 31,510 games with a closing moneyline and a favorite. Explore 2018-21: 14,491 favorites on 463 days
(ESPN's consensus; most of 2019 has none). Holdout, looked at once: 17,019 on 451 days (consensus 2022-23, DraftKings 2026-27 to date). Ranges are 95% unless marked, whole days resampled.

## Test C: legs that win together. Fails.

"Together" compares pairs of favorites on one day with pairs on different days of the same season: the part that comes from games being linked. Mispriced favorites move "real minus
independent" but not "together" (checked on made-up seasons). All figures are points of pair win rate.

| Pairs of same-day favorites | Pairs | Real minus independent win rate | Together | Needed to cover two legs' cut |
|---|---|---|---|---|
| Explore | 391,632 | +0.1 points [-0.8, +1.0] | -0.03 [-0.10, +0.04] | +2.4 |
| **Holdout** | 539,461 | **-0.5 points [-1.4, +0.4]** | **-0.02 [-0.08, +0.04]** | **+2.3** |
| Holdout, DraftKings only | 207,508 | -2.4 points [-3.7, -1.1] | -0.08 [-0.16, +0.01] | +2.3 |

The most the holdout range allows is about one sixtieth of what is needed. Counting every pair equally, instead of by tickets, gives -0.01 [-0.05, +0.04].

Three narrower pairs, holdout, 98.3% ranges. Same-conference pairs were part of the task; the exact definitions, and home pairs, were named in the code before the first run.

| Pairs | Pairs | Explore, together | Holdout, together |
|---|---|---|---|
| Both games inside one conference | 16,160 | -0.52 [-0.96, -0.10] | +0.03 [-0.36, +0.41] |
| Both favorites from one conference, non-conference games | 7,337 | -0.10 [-0.69, +0.50] | +0.09 [-0.48, +0.65] |
| Both favorites at home | 227,395 | -0.05 [-0.16, +0.08] | +0.03 [-0.08, +0.14] |

None passes. The one explore result clear of zero (favorites in one conference winning together less often) was gone in the holdout.

For betting purposes, college games on one day are independent.

## What a ticket costs

Expected return at DraftKings' closing prices, 2026-27.
The cut has to be taken out of the price by a method, and the method matters. The registered power method puts most of it on underdogs; an even split shares it. Each cell is
**power / even split**. *Made after the first run:* power fits college better (explore favorites won 72.7%, power said 72.6%, even split 71.1%; log score better by 2.2 per 1,000 games,
standard error 0.5, and by 1.3, standard error 0.7, on DraftKings alone).

| Leg price | Legs seen | 1 leg | 3 legs | 5 legs | 10 legs |
|---|---|---|---|---|---|
| -1000 or shorter | 1,262 | -0.7% / -3.3% | -2% / -10% | -4% / -16% | -7% / -29% |
| -999 to -500 | 750 | -1.5% / -4.0% | -4% / -12% | -7% / -19% | -14% / -34% |
| -499 to -300 | 1,004 | -1.9% / -4.1% | -6% / -12% | -9% / -19% | -18% / -34% |
| -199 to -150 | 981 | -3.0% / -4.1% | -9% / -12% | -14% / -19% | -26% / -34% |
| -149 to -110 | 1,484 | -3.8% / -4.2% | -11% / -12% | -18% / -19% | -32% / -35% |
| -109 to +109 | 727 | -4.6% / -4.4% | -13% / -13% | -21% / -20% | -38% / -36% |
| +110 to +149 | 1,262 | -5.1% / -4.1% | -15% / -12% | -23% / -19% | -41% / -34% |
| +200 to +299 | 1,124 | -9.0% / -4.1% | -25% / -12% | -38% / -19% | -61% / -34% |

Heavy favorites cost least per leg, and the results mostly agree: legs of -1000 or shorter returned 0.0% on explore (2,395), -1.4% on the consensus holdout (1,690) and +0.2% at DraftKings
(1,262). That is close to free, not a profit, and a leg pays under 10%. From -999 to -300 DraftKings alone was dearer than either method says: -3.8% (750) and -6.1% (1,004).

## Boosts

Profit boost needed to break even (power / even split). Every added leg raises it. Legs from -150 to +150 need about the least at 1 to 4 legs whichever method is right.

| Leg price | 1 leg | 2 | 3 | 4 | 6 | 10 |
|---|---|---|---|---|---|---|
| -1000 or shorter | 18% / 84% | 18% / 87% | 18% / 91% | 19% / 94% | 20% / 102% | 22% / 118% |
| -999 to -500 | 11% / 32% | 12% / 35% | 13% / 38% | 14% / 42% | 16% / 49% | 21% / 68% |
| -499 to -300 | 9% / 20% | 11% / 23% | 12% / 26% | 13% / 30% | 16% / 37% | 24% / 57% |
| -199 to -150 | 8% / 12% | 11% / 15% | 13% / 18% | 15% / 22% | 21% / 31% | 36% / 53% |
| -149 to -110 | 9% / 10% | 12% / 13% | 15% / 17% | 19% / 21% | 27% / 30% | 47% / 54% |
| -109 to +109 | 10% / 9% | 13% / 12% | 18% / 16% | 22% / 21% | 33% / 31% | 61% / 56% |
| +110 to +149 | 10% / 8% | 14% / 11% | 19% / 15% | 24% / 19% | 38% / 28% | 70% / 51% |
| +200 to +299 | 14% / 6% | 23% / 10% | 33% / 14% | 46% / 18% | 76% / 29% | 156% / 52% |

DraftKings favorites of -149 to -110 returned -9.6% (1,432 legs, give or take 4.7), worse than either method says. Their underdogs returned +2.2%, and in 2018-23 the favorites did better, so it is unsettled (2026-12-23-parlay-boosts.md). Three of them with a 30% boost returned -5%: never build a ticket from favorites only.

What published offers are worth per unit staked on their best same-price ticket, by the worse of the two methods. The terms come from search extracts of the linked pages, which could not be
opened from here: check them in the app. Many were for other sports or have ended. Three legs reach +400 at about -140 each or longer.

| Offer | Best ticket | Wins | Worth |
|---|---|---|---|
| Stake back as a bonus bet on any loss, 3+ legs, +400 ([BetMGM, March 2025](https://sports.betmgm.com/en/blog/ncaab/march-matchups-no-sweat-parlay-bm03/); [FanDuel, Jan 2025](https://www.fanduel.com/research/fanduel-nba-promo-offer-no-sweat-sgp-for-tnt-tuesday-nba-games-1-7-25)) | 3 legs, -150 to +150 | 7% to 16% | +42% to +45% |
| 100% on any single bet, $25 at most (Caesars welcome offer, [third party, March 2026](https://wtop.com/sports/2026/03/caesars-sportsbook-promo-code-wtopdyw-claim-10-x-25-double-winnings-for-nba-cbb-games-friday/)) | one leg, +200 to +299 | 27% | +55% |
| 50% on any bet, -200 or longer ([FanDuel, NBA, Dec 18, 2026](https://www.fanduel.com/research/fanduel-nba-promo-50-profit-boost-for-today-dec-18)) | one leg, +200 to +299 | 27% | +23% |
| 50%, 3+ legs, +400 ([BetMGM token](https://sports.betmgm.com/en/blog/promotion-betmgm-any-sport-parlay-boost-token-bm03/), also 25% and 33%) | 3 legs, -150 to +150 | 7% to 16% | +24% to +25% |
| 30%, 3+ legs, +100 ([FanDuel, NBA, Nov 29, 2026](https://sportsbook.fanduel.com/promotions/LONBAPARPBT1129)) | 3 legs, -150 to +150 | 7% to 16% | +9% to +10% |
| Stake back as a bonus bet if exactly one leg loses, 4+ legs, +400 ([BetMGM, college football](https://sports.betmgm.com/en/blog/college-football/betmgm-promo-college-football-same-game-parlay-insurance-bm03/)) | 4 legs, -199 to -150 | 14% | +7% |
| 20%, 3+ legs, +300, $50 at most ([theScore Bet, WNBA](https://thescorebethelp.zendesk.com/hc/en-us/articles/36894719251853-20-WNBA-Parlay-Profit-Boost)) | 3 legs, -150 to +150 | 7% to 16% | +1% to +2%, about $1 |
| Stake back if one of 5+ legs loses, each -200 or longer (FanDuel, [third party](https://www.sportsbettingdime.com/guides/bonuses/parlay-insurance/)) | none | | -1.7% or worse |
| Growing with legs, 2.5% for 2 to 100% for 20, no leg shorter than -1000 (bet365, [third party](https://sailgp.com/us-betting-promos/bet365-sportsbook/parlay-boost)) | 20 legs, -999 to -500 | 3% to 5% | unsettled: +45% on power, -15% on the even split |

The 20-leg ticket is the one open lead. It pays only if a -999 to -500 leg costs less than 3.2%. Those legs returned -1.2% on explore (1,820), -1.8% on the consensus holdout (1,364) and -3.8% at
DraftKings (750, give or take 3.1), so it can't be called. It also needs bet365's own prices and its official terms, and we have neither.

A bonus bet is counted at 64% of its size, which means spending it on one +200 to +299 underdog. Spent on a -500 to -150 favorite it is worth 20% to 35%.

**Do books trim a parlay across games?** Not by any rule found. [DraftKings](https://sportsbook.draftkings.com/help/how-to-bet-parlay) and
[BetMGM](https://sports.betmgm.com/en/blog/how-to-calculate-parlay-odds-payout/) publish plain multiplication. Same-game parlays are priced apart, and BetMGM may void related legs.
Limits: DraftKings may hold a ticket's net payout to $1,650,000 ([Massachusetts rules, Oct 7, 2026](https://massgaming.com/wp-content/uploads/DraftKings-House-Rules-10.7.26.pdf)),
FanDuel to $1 million ([2024 rules](https://massgaming.com/wp-content/uploads/FanDuel-House-Rules-6.6.24.pdf)).

## Parlays against the same legs bet alone

Exact arithmetic, not results: 480 legs that pay -200, one unit a leg, the same total money either way.

| A leg is worth | Tickets of | Expected | Typical swing | Chance of finishing ahead | Longest losing run (typical) | Best stake | Season's growth at best stake |
|---|---|---|---|---|---|---|---|
| -3% | 1 leg | -14u | 16u | 17% | 5 | 0 | 0 |
| -3% | 3 legs | -42u | 57u | 22% | 13 | 0 | 0 |
| -3% | 6 legs | -80u | 159u | 23% | 28 | 0 | 0 |
| 0% | 1 leg | 0 | 15u | 48% | 5 | 0 | 0 |
| 0% | 3 legs | 0 | 58u | 49% | 12 | 0 | 0 |
| 0% | 6 legs | 0 | 173u | 40% | 25 | 0 | 0 |
| +2% | 1 leg | +10u | 15u | 72% | 5 | 4.0% | +21% |
| +2% | 3 legs | +29u | 59u | 68% | 11 | 2.6% | +13% |
| +2% | 6 legs | +61u | 182u | 54% | 23 | 1.2% | +6% |
| +5% | 1 leg | +24u | 15u | 94% | 5 | 10.0% | +239% |
| +5% | 3 legs | +76u | 61u | 89% | 10 | 6.6% | +126% |
| +5% | 6 legs | +163u | 197u | 74% | 21 | 3.3% | +50% |

- With a losing leg, 3-leg tickets lose three times as much on average. They finish ahead a little more often only because their results are wilder.
- With a real edge, a parlay earns more per dollar staked, but a bankroll can safely hold much less of it. Singles grew faster at every edge and leg count tried.
- **A parlay beats singles in three cases:** a boost or refund is offered only on parlays; the book caps each bet and the singles are already at the cap (3 legs worth +5% make +0.150u as
  singles, and a ticket on top adds +0.158u); or money is short and swings don't matter. The last two need legs that win on their own.

**Verdict:** dead for test C. Stacking multiplies what a leg is worth and adds nothing to it. Bet a parlay only for a boost of 30% or more, or a refund on any loss: the fewest legs allowed (one, if the offer allows it), each
about -150 to +150, from different games, sides drawn at random and not all favorites, and only where the two sides' implied chances add to 106% or less. Stake the offer's maximum or a quarter of
the best stake (about 0.3% of the bankroll for a 30% boost), whichever is less. Checked on real results in [boosted parlays](2026-12-23-parlay-boosts.md).

**Not checked:** most offers' maximum stakes (shown only after login), which offers the owner gets, and prices at any book but DraftKings.

**Hand-off:** none.
