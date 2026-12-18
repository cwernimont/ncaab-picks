# Betting strategy: timing, price, staking, guardrails and the desk's own edges

**Hypothesis:** the desk can add value regardless of the signal through which line it bets
(open or close), which prices it takes, how many plays it makes and how it stakes them. The
market may also misprice some kinds of games from a bettor's angle (big favourites,
"ranked" teams, totals, key numbers, early lines, DraftKings' price shading).

**Data:** every season with lines, replayed day by day through the live model (ratings
from earlier games only, slate calibration fitted against the open and against the close).
Explore: 2015-2023, 36,709 games, consensus closing number only, graded at -110. Holdout:
2026-2027 (to Dec 17), 6,091 games, DraftKings open and close with prices. Questions that
need the open use 2026 (4,649 games) as explore and 2027 (1,306) as holdout. Studies:
`lab/studies/strategy_replay.py` (cache, cleaning, yardsticks), `strategy_selection.py`
(timing, price, volume, guardrails; matches `picker.select` pick for pick, 250/250 on 2027),
`strategy_market.py` (model-free rules, key numbers, correlation, drift),
`strategy_staking.py` (bankroll simulation, bets to significance, what CLV is worth).
Labels: **HOLDS** (profitable in explore and holdout, holdout beats its break-even, 200+
holdout bets), **FADES**, **THIN** (under 200 holdout bets). About 60 model-free rules and
20 model filters were tested, so a few "wins" are expected by chance alone.

## Two data problems found first (both fixed in the studies, both matter for live money)

1. **~1% of the 2015-2023 consensus spreads are wrong.** Where they differ from the model by
   10+ points they miss the final margin by 15-18 points (the model by 9-10). Left in, the
   model's biggest gaps "win" 87% (172-26) and MAX_RAW_EDGE looks like it blocks a fortune.
   Dropped (`suspect`, 298 games).
2. **~1% of DraftKings' recorded opening spreads are for the other side** (open +7.5, close
   -7.5; 76% neutral-site November events). The flipped open misses the margin by 15.4 points,
   the close by 8.1. Left in, "bet the model at the open, raw edge 6+" shows 68% wins and
   +5.8 points of CLV. A few opening totals are also 8-13 points off. Blanked (`bad_open`).
   **Hand-off to Data:** check whether the live feed's *first observed* line can be flipped
   the same way on neutral-site games; a flipped 2.5 makes a 5-point phantom edge that
   MAX_RAW_EDGE (8) would let through.

## Result

### 1. Timing: the model's information is in the opener, not the close

Same model side, every game, raw edge 3+, no other guardrails:

| | 2026 open | 2026 close | 2027 open | 2027 close |
|---|---|---|---|---|
| Spread | 50.2%, ROI −4.9%, CLV +0.45 | 50.4%, −4.3% | 51.1%, −2.8%, CLV +0.63 | 48.6%, −7.6% |
| Total | 52.5%, ROI −0.0%, CLV +0.56 | 51.0%, −2.8% | 52.1%, −0.7%, CLV +0.52 | 46.2%, −11.9% |

The live desk (all settings, flat 1u): 2026 open −3.9% (CLV +0.35) vs close −3.1%; 2027 open
−6.8% (CLV +0.19) vs close −16.8%. The line moves toward the model between open and close
(+0.2 to +0.6 points a bet), so the model knows something the opener doesn't, but by the
close the market has it and more. At the open the model lost less in 4 of 6 cells (all of
2027, 2026 totals) and was within a point in the other two (2026 spreads, 2026 desk). At the close, about three quarters of the desk's picks
(2026 78%, 2027 70%) are games where the line moved *away* from the model since the open;
with no daily cap those bets went 49.4%, ROI −5.1% (n=1,177) and 45.7%, −12.3% (n=420). An hour or two before tip is
close to the closing number for this purpose; until `lines.history` has a few weeks, treat
it as the close.

### 2. Price

- No free lunch in cheap juice. DraftKings posts half-point spreads only (no pushes in 6,091
  games) and moves the price instead. Spread sides at −105 or better cover 49.5% (2026) /
  46.7% (2027) against a 50.8% break-even; sides at −115 or worse cover 50.5% / 53.4% against
  53.8%: on spreads the shade is information and roughly fair. On totals it isn't: the
  −115 side covers 49.6% / 49.7% against 53.5% (ROI −7%), the −105 side 50.4% / 50.9% (−1.6% /
  −0.6%). Plus-money spread sides: 47.5% (be 49.6%), n=303. Don't pay up on totals.
- The desk's own picks priced −115 or worse lost most (2026 −12%, 2027 −25%; n=74/25, thin).
- **Positive outlier, THIN:** the model's spread side when DraftKings already charges −115 or
  more for it (the book leans the same way): 2026 54.7%, ROI +1.5% (n=583); 2027 59.5%, +10.4%
  (n=148). Caveat: the 2027 number was printed before this rule was written down, so treat it
  as explore; it needs Jan-Mar 2027 games. The totals twin at the open (model side priced −112
  or worse, raw 3+): 2026 +3.9% (n=338), 2027 +6.5% (n=146, CLV +1.16): **THIN**.

### 3. One market per game, both markets, correlation

Spread and total results in the same game are independent (desk games with both bets: both
win 25.2% vs 24.5% if independent, 2015-23; 23.5% vs 24.5%, 2026-27). Favourite + over by
spread size is within 1.5 points of independence everywhere (a +264 two-team parlay needs
27.5%; best cell 26.3%). One-per-game changed nothing (−3.0% vs −2.9%). No correlation rule
needed; no same-game parlay edge.

### 4. Volume (MAX_PLAYS_PER_DAY)

Top 1 a day by EV: 2015-23 +0.6% (n=955), 2026-27 −16.1% (n=150). Top 2: +0.4% / −12.0%.
Top 8 (live): −2.9% / −7.5%. All: −4.0% / −6.1%. The EV ranking helped in explore and hurt in
holdout: **FADES**. No evidence for changing 8.

### 5. Guardrails

| Setting | Evidence | Call |
|---|---|---|
| `MIN_EV` 0.03 | 0.00: −3.4% / −6.0%; 0.03: −2.9% / −7.5%; 0.05: −1.8% / −7.0%; 0.08: **+2.2%** (n=1,231) / **−19.3%** (n=433). Explore says raise it, holdout says the biggest gaps are the worst. | Keep. It's a function of `MODEL_WEIGHT`, which is unsupported; revisit after the Model refit. |
| `MAX_RAW_EDGE` 8/12 | Clean data: 99/99 adds 34 bets in 2015-23 (−2.6% vs −2.9%) and 2 in 2026-27. Model total side at raw 8-12 in 2026-27: 41.9%, −20.2% (n=136). Its real job is blocking bad lines (finding above). | Keep. |
| `MAX_ABS_SPREAD` 20 | Model side at \|spread\| 20+: −3.1% (n=483) / −5.2% (n=177). Spread desk at 20 vs none: −2.4% vs −3.2% (2015-23), −6.1% vs −3.9% (2026-27). Mixed. | Keep. |
| `MAX_PLAYS_PER_DAY` 8 | Section 4. | Keep. |
| `MAX_UNITS` 3 | Section 6. | **1.0** (changed). |

### 6. Staking

Bankroll simulation, 20,000 paths of 2,000 bets on DraftKings' real price mix (mean
break-even 52.36%), 100u bankroll:

| True win rate (at −110) | Plan | P(down) after 500 / 1000 / 2000 | Median max drawdown | P(hit −50u) | P(ruin) |
|---|---|---|---|---|---|
| 50% | flat 1u | 85% / 93% / 98% | 99% | 90% | 51% |
| 50% | desk 3u cap, probability 5 pts too high | 85% / 93% / 98% | 99% | 90% | 51% |
| 53% | flat 1u | 39% / 35% / 29% | 31% | 11% | 0.5% |
| 53% | desk, 3u cap (rules before this study) | never bets: quarter-Kelly < 0.5u and EV < 3% | | | |
| 53% | desk 3u cap, probability 5 pts too high | 39% / 35% / 33% | 64% | 48% | 21% |
| 53% | desk **1u cap**, probability 5 pts too high | 39% / 35% / 29% | 31% | 11% | 0.5% |
| 54% | flat 1u | 23% / 15% / 7% | 23% | 2% | 0% |
| 54% | desk, 3u cap | 24% / 16% / 8% | 13% | 0% | 0% |
| 55% | flat 1u | 12% / 5% / 1% | 18% | 0.3% | 0% |
| 55% | 1/2 Kelly, compounding | 19% / 11% / 4% | 55% | 11% | 0% |
| 55% | full Kelly, compounding | 28% / 20% / 12% | 84% | 46% | 3% |

- **Sizing on an overstated probability is the real danger.** The live probability takes
  35% of every model-vs-market gap as real; the backtest measures 0-7%. In the replay the
  desk's Kelly stakes lost more than flat 1u in every DraftKings cell: 2026 close −71u vs
  −23u, 2027 close −90u vs −42u, open −76u vs −40u. Capping at 1u: 2026-27 close −198u → −70u,
  2015-23 −132u → −120u, 2026-27 open −76u → −43u. It never cost money anywhere.
- **Telling skill from luck by win-loss is hopeless at realistic edges:** proving a true 53%
  bettor beats −110 (95% one-sided, 80% power) takes 40,241 bets; 54%: 5,878; 55%: 2,244;
  56%: 1,174. A true 54% bettor is still below break-even after 500 bets 22% of the time; a
  coin-flipper shows 55%+ after 250 bets 5.7% of the time.
- **CLV is ~20-40x faster.** A side's CLV has an SD of ~1.5 points (spreads) / ~2.5 (totals).
  Proving +0.5 points of mean CLV takes ~60 spread bets or ~160 total bets; +0.25 points takes
  ~230 / ~630. What a point is worth, measured on 2026-27 (bet the open on the side the line
  moved toward): spreads +1 point 53.0%, +2 58.7%; totals +1 53.5%, +2 56.0%, +3 61.7%.

### 7. Market inefficiencies, desk angle (model-free)

| Rule | Explore 2015-23 @ −110 | Holdout 2026-27 @ DK price | Label |
|---|---|---|---|
| Dog +12.5 to +20 | 52.8%, +0.7% (n=4,804) | 51.9%, −0.9% (n=778) | FADES |
| Over, total under 130 | 52.8%, +0.8% (n=2,831) | 47.2%, −9.6% (n=108) | THIN |
| Dog +7.5 to +12 | 50.4%, −3.7% | 54.3%, **+3.6%** (n=1,381) | no edge in explore |
| Neutral-site dog | 49.3%, −5.9% | 54.3%, +3.4% (n=832) | no edge in explore |
| Under, top-25 vs top-25 (our rank) | 50.5%, −3.6% | 57.2%, +9.0% (n=152) | no edge in explore |
| Fade top-25 favourite vs unranked | 50.5%, −3.5% | 50.5%, −3.8% | dead |
| Home favourite 10+ | 48.2%, −7.9% | 48.5%, −7.2% | dead (the other side is also below break-even) |
| Follow / fade a 2+ point spread move (bet the close) | 2026: −5.9% / −2.8% | 2027: −3.5% / −5.6% | dead |
| Follow / fade a 3+ point total move | 2026: −1.4% / −7.6% | 2027: −0.6% / −8.4% | dead (the move is right, priced in) |

Everything else (≈40 rules: home/away, favourite sizes, slate size, Saturdays, March,
implied team totals, overs/unders by total size, conference games) lost in explore.

- **Key numbers: college basketball has none.** The favourite wins by exactly k points
  3.1-4.7% of the time for every k from 1 to 15 (NFL's 3 is ~15%). A half point onto or off
  any number is worth about 10-11 cents (−110 → −120/−121). Alt lines priced worse than that
  lose; there is no "buy through the 3" play.
- **Early lines lean toward favourites at DraftKings.** Betting every underdog at the open:
  2026 52.2% (CLV +0.08), 2027 52.9% (CLV +0.49); dogs of 10+: 53.5% (+1.9%, n=1,139) and 54.0%
  (+3.1%, n=507, CLV +0.66). By our explore/holdout rule this **HOLDS** inside the DraftKings
  seasons, but 2015-2023 consensus closes don't show it (big dogs 50.4-52.8%). Treat it as a
  2026-27 DraftKings pattern (keep watching), not a law.

### 8. Odd filters and open-line candidates (chosen on 2026, tested once on 2027)

| Candidate | 2026 explore | 2027 holdout | Label |
|---|---|---|---|
| Model's **under**, raw 3+, at the open | 55.0%, **+5.0%** (n=462, CLV +0.50) | 53.6%, **+2.1%** (n=239, CLV +0.69) | **HOLDS** (interval ±12%: not proven) |
| Model total side DK already shades (−112 or worse), raw 3+, open | 55.3%, +3.9% (n=338) | 56.8%, +6.5% (n=146, CLV +1.16) | THIN |
| Model spread side DK shades (−115 or worse), raw 2+, close | 54.7%, +1.5% (n=583) | 59.5%, +10.4% (n=148) | THIN (holdout seen early) |
| Model total side, raw 2+, open | 52.6%, +0.3% (n=1,801) | 50.5%, −3.7% (n=699) | FADES |
| Model spread side DK shades (−112 or worse), raw 3+, open | +0.8% (n=379) | −7.6% (n=159) | THIN, negative |
| Desk bets where the line didn't move | +2.2% (n=310) | −18.0% (n=132) | THIN, negative |
| Line moved toward / against the model (desk at close) | −4.1% (n=146) / −5.1% (n=1,177) | +7.4% (n=115) / −12.3% (n=420) | keep watching |
| Fade the model's biggest total gaps (raw 9+) | 2015-23: −15.0% | 2026-27: +16.1% (n=89) | FADES |
| No bets before January | 2015-23: −6.0% | 2026-27: −0.7% | dead (Nov-Dec 2026-27 is −10.6%, but 2015-23 Nov-Dec was the better half) |

### 9. Cross-check with the situations study (`2026-12-18-situations-and-market.md`)

- **Fade DraftKings' opening neutral-site favourite** survives the flipped-open cleaning, but its
  CLV mostly doesn't: raw 2026 56.5% (+7.6%, n=558, CLV +0.57), 2027 57.7% (+9.6%, n=274, CLV
  +1.57); with flipped opens blanked 55.6% (+5.9%, n=522, CLV +0.09) and 56.2% (+6.7%, n=249,
  CLV +0.53). Still **HOLDS** on ROI; the "line moves our way 1.5 points" part was largely the
  data error. It's the best desk-side candidate in either study.
- That study found 2015-2023 neutral-site consensus spreads flipped 15-33% of the time. My
  model-free neutral rules on the explore seasons ("neutral dog" −5.9%) are contaminated by it
  and shouldn't be read as evidence against neutral-site dogs.
- Its "lopsided opening juice is a tell" agrees with section 2: on spreads, DraftKings' shade
  points the right way.

## The playbook

Picks stay paused (`PICKS_PAUSED = True`). The desk runs as a **shadow book**: every day,
record what `picker.select` would bet, at the price and time it would bet it, and grade it on
CLV. Nothing here is strong enough to stake money.

1. **When to bet:** as early as the line exists (the first run that sees a DraftKings number),
   never "wait for the close". The model did better or within a point at the open in every
   season × market cell, and the line moves toward the model by +0.2 to +0.6 points.
   A pick the market has moved away from by the time we see it is a pass.
2. **What to bet, in order of evidence:** (a) model-free: the underdog against DraftKings'
   opening neutral-site favourite (HOLDS after cleaning, ~56% both seasons; section 9);
   (b) the model's under on totals at the open, raw edge 3+ (HOLDS, small); (c) totals and
   spreads where DraftKings' price shade already agrees with the model (THIN, both seasons
   positive). Skip spreads past 20,
   gaps past 8 (spread) / 12 (total), and any game whose line flipped sign or moved 7+ points
   (bad data, not value).
3. **Price:** on spreads take the number DraftKings posts and don't chase plus money or cheap
   sides (they're cheap because they cover less). On totals avoid −115 or worse unless the
   model and the shade agree. Never pay more than ~10 cents for a half point.
4. **Both markets in one game:** fine; results are independent. No same-game parlays.
5. **Stake:** flat 1u (`MAX_UNITS = 1.0`, `MIN_UNITS` 0.5 still applies) until the model's
   probability is calibrated. Quarter Kelly only after the Model's refit shows a supported
   `MODEL_WEIGHT` and the shadow book's CLV backs it. Never full or half Kelly: at a true 55%
   they halve the bankroll 46% / 12% of the time.
6. **Plays per day:** up to 8; the EV ranking carries no reliable information.

**What would turn picks back on** (all three):
1. **CLV:** the shadow book shows mean CLV ≥ +0.5 points vs the pregame/closing number with a
   95% interval above zero: about 60 spread or 160 total bets (two to four weeks of play).
2. **Model:** the Model division's refit finds a blend weight on the model vs the close whose
   interval excludes zero, and `MODEL_WEIGHT` is set from it (`MIN_EV` and Kelly depend on it).
3. **Price-adjusted ROI:** at least one of the playbook rules above keeps a positive ROI at
   DraftKings' prices on 200+ new games after today (Jan-Mar 2027).

**Verdict:** keep watching. No timing, price, volume or market rule beats DraftKings by itself.
The desk's controllable wins are defensive: bet early, cap stakes at 1u, keep the guardrails,
and block bad lines. Positive outliers to track: neutral-site opening favourites faded (HOLDS, ROI
only), model unders at the open (HOLDS), model + DraftKings shade agreement (THIN), DraftKings
underdogs at the open (HOLDS in 2026-27 only).

**Settings changed:** `MAX_UNITS` 3.0 → 1.0 (section 6). Effect on recent picks: of the four
picks locked on 2026-12-18 before the pause, Pepperdine–Montana (home +3.5, −104) would have
been 1u instead of 2u; the ledger is append-only, so existing picks keep their stakes. While
picks are paused it changes nothing live.

**Hand-off:** Data: flipped opening spreads on neutral-site games and suspect 2015-2023
consensus spreads (section above). Model: the open-vs-close result says the model's
information is real but early; the refit should be judged against the open as well as the close.
