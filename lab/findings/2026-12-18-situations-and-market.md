# Situations and market behavior: 1,388 rules, three worth watching

**Hypothesis:** the efficiency model has no edge against DraftKings' close
([betting backtest](2026-12-18-betting-backtest.md)), so any edge has to come from what ratings
can't see: the schedule (rest, travel, letdowns, lookahead, revenge, March) and the book's own
habits (how it prices favorites, home dogs, neutral sites, key numbers, totals at the extremes,
moves and juice). Each idea and why the market might miss it is in `lab/IDEAS.md`.

**Data:** every D1-vs-D1 game in `data/games/` for 2015-2027. Closing spread and total: 48,274
games (2015-2023 from ESPN's consensus feed, 2026-2027 from DraftKings). Openers and prices
exist only for DraftKings: 2026 (4,727 games) and 2027 through Dec 17 (1,952, Nov-Dec only).
Context (rest, road streaks, last result, meetings, next opponent) is built from all games one
day at a time, so nothing from game day or later leaks in. Studies:
`lab/studies/situations.py` (`--pairs`), `lab/studies/market_behavior.py`, shared engine
`lab/studies/spots.py`. Output: `lab/out/situations_*.csv`, `lab/out/market_*.csv`.

**Method:** each spot names a team (or a game, for totals). Explore seasons choose back or fade
(over or under); that one choice is graded on seasons it never saw. Closing-line spots: explore
2015-2022, 2023 reported apart, holdout 2026-2027. Opener/price spots: explore 2026, holdout
2027. Labels: **HOLDS** (beat 52.38% on explore and holdout), **FADES** (explore only),
**THIN** (holdout under 100 bets). q = Benjamini-Hochberg over every rule in its table, both
sides counted. Each table also prints how many survivors pure luck would give (a no-edge rule
beats 52.38% on a few hundred bets 15-30% of the time).

Honesty notes: (1) the spot list was written and committed before the final run (9d45c7d). A
development run on partial data showed holdout numbers; no spot was added or changed after that.
The only later edits were removing two mirror-image duplicates and the data fix below, which
removed winners rather than adding any. (2) Lines before 2026 are consensus closes with no price,
graded at -110. 2023 has no openers.

## A data problem: pre-2026 neutral-site spreads are often pinned to the wrong team

Share of closing spreads (6+ points) that fit the final margin far better with the sign
flipped. About 10% happens by chance:

| Season | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2026 DK | 2027 DK |
|---|---|---|---|---|---|---|---|---|---|---|---|
| home/away games | 10% | 10% | 11% | 10% | 11% | 9% | 11% | 9% | 10% | 10% | 8% |
| neutral site | 12% | 17% | 15% | 21% | 13% | **33%** | 19% | **26%** | **24%** | 10% | 12% |

In 2020, the favorite in neutral-site games with a 10+ spread won outright only 51 of 82 times.
These flipped lines made "fade 10+ point neutral favorites" look like a 57.8% edge (n=838) on
the 2015-2022 consensus seasons. Spread studies now skip pre-2026 neutral games (`spots.spread_ok`).
With them gone, "fade 10-19.5 point favorites" drops from 52.7% (n=8,180) to 52.2% (n=7,433), under
break-even. **Anyone using 2015-2023 neutral-site spreads (March studies, ratings backtests) should
filter them the same way.** Totals are unaffected. The Data division should hear about this.

## Positive outliers (every explore winner, none hidden)

Win % (bets). ROI is at the actual DraftKings price where one exists, otherwise -110.
CLV = points the line moved toward the bet when it's taken at the open (holdout).

| Label | Spot | Bet | Explore | q | 2023 | Holdout | ROI | Open CLV |
|---|---|---|---|---|---|---|---|---|
| **HOLDS** | **Opening line: neutral-site favorite** (DK) | fade, at the open | 56.3% (554) | **0.02** | - | **56.0% (318)** | **+6.3%** | **+1.59** |
| **HOLDS** | **Team on an ATS skid of 4+ non-covers** | back | 53.1% (2,482) | 0.13 | 51.7% (458) | 53.1% (561) | +1.5% | +0.11 |
| **HOLDS** | Opening line: one side juiced -120 or worse, other -105 or better (DK) | back the dear side, at the open | 53.3% (270) | 0.38 | - | 59.4% (143) | +7.9% | +0.75 |
| HOLDS | No spread move, one side's price 10c+ dearer by the close (DK) | back the dear side, at the close | 53.3% (321) | 0.98 | - | 56.6% (106) | +5.5% | 0.00 |
| HOLDS | Closing juice -120 or worse vs -105 or better (DK) | back the dear side | 52.8% (305) | 0.98 | - | 53.0% (100) | **−4.2%** at price | - |
| HOLDS | Back-to-back vs rested opponent | fade | 55.3% (76) | 0.66 | 50.0% (14) | 53.2% (171) | +1.4% | +0.47 |
| THIN | Closing total 125 or lower | over | 55.5% (842) | 0.05 | 51.5% (194) | 38.5% (13) | - | - |
| THIN | Neutral fav 10+ at the close (DK only) | fade | 56.4% (94) | 0.35 | - | 60.5% (43) | +15.9% | - |
| THIN | Conference tournament favorite (DK 2026 only) | fade | 55.2% (268) | 0.44 | - | no March yet | - | - |
| THIN | Conf tourney team on its 2nd+ straight day vs a rested team (DK) | back | 54.2% (118) | 0.71 | - | no March yet | - | - |
| THIN | NCAA/NIT/postseason favorite (DK) | back | 54.5% (77) | 0.71 | - | no March yet | - | - |
| FADES | Third game in five days vs a fresher team | back | 53.2% (795) | 0.28 | 46.1% (102) | 45.9% (194) | −12.5% | −0.36 |
| FADES | Home team coming off an 8+ day layoff | fade | 52.9% (1,222) | 0.25 | 46.5% (142) | 45.2% (219) | −13.3% | −0.05 |
| FADES | Free-throw luck last game (+5 makes vs 70%) | fade | 54.5% (805) | 0.14 | 50.0% (116) | 48.0% (296) | −7.8% | +0.05 |
| FADES | Last regular-season home game (senior day) | back | 54.1% (1,006) | 0.14 | 56.7% (157) | 50.6% (166) | −4.0% | −0.10 |
| FADES | Came back from 15+ down to win last game | fade | 52.6% (685) | 0.48 | 54.5% (132) | 45.3% (192) | −13.3% | −0.07 |
| FADES | After beating a strong team | fade | 52.4% (1,815) | 0.25 | 48.8% (242) | 49.9% (481) | −4.6% | +0.16 |
| FADES | Covered the 1st meeting by 15+ | fade | 52.5% (1,459) | 0.26 | 49.1% (228) | 51.0% (204) | −2.4% | +0.19 |
| FADES | Both teams' last 3 went 30+ under (total) | under | 53.9% (419) | 0.51 | 57.5% (80) | 46.4% (112) | −11.3% | +0.08 |
| FADES | Both teams hot from three last game (total) | over | 52.7% (938) | 0.51 | 52.2% (203) | 43.7% (309) | −16.5% | +0.05 |
| FADES | Opening home fav 10+ (DK) | fade, at the open | 52.5% (924) | 0.38 | - | 51.2% (799) | −2.3% | +0.20 |
| FADES | Total dropped 2.5-4 open→close (DK) | under, at the close | 53.4% (485) | 0.98 | - | 50.9% (277) | −2.5% | - |
| FADES | Spread moved 2.5-3.5 toward a team (DK) | fade it, at the close | 52.9% (344) | 0.98 | - | 51.9% (208) | −2.1% | - |
| FADES | Favorite flipped open→close (DK) | back the new fav | 53.9% (258) | 0.98 | - | 39.6% (134) | −23.4% | - |

**Pairs** (two spots on the same team, or a spot plus a market modifier such as "is a dog"):
548 pairs = 1,096 rules. 204 beat 52.38% on explore; 61 had 100+ holdout bets; **16 held,
and pure luck predicts ~16.3**. The pair scan as a whole found nothing beyond chance. The pairs
worth naming are the ones that repeat the ATS-skid theme:

| Pair | Bet | Explore | 2023 | Holdout |
|---|---|---|---|---|
| ATS skid 4+ **and a dog** | back | 54.2% (1,370) | 52.1% (265) | 54.5% (288), +4.1% |
| ATS skid 4+ and on the road | back | 53.0% (1,241) | 50.7% (229) | 54.8% (241) |
| Losing streak 5+ and a 10+ point dog | back | 53.7% (1,398) | 51.2% (213) | 53.5% (331) |
| Lost at home to this team, now the road dog | back | 52.6% (2,920) | 49.1% (495) | 52.4% (454) |

All q ≥ 0.24. Of the other 12 that held (letdown after an upset win as a fav, win streak 7+
as a 10+ fav, home after 3+ away on a Saturday...), most dipped below 50% in 2023 or have
fewer than 200 holdout bets.

**Season by season** for the two leads (win % / bets):

- ATS skid 4+, back: 15: 54%/233 · 16: 53%/252 · 17: 58%/188 · 18: 52%/246 · 19: 52%/429 ·
  20: 53%/426 · 21: 53%/275 · 22: 52%/433 · 23: 52%/458 · 26: 52%/432 · 27: 57%/129.
  **Above 50% in all 11 seasons**, but only twice clearly above break-even.
- Neutral favorite at the DK open, fade: 2026 Nov-Dec 60.6% (208), 2026 March 53.9% (332),
  2027 Nov-Dec 56.0% (318). The line moves toward the dog (+1.5 pts CLV) in Nov-Dec and barely
  in March (+0.03). This is a **holiday-tournament effect**. Bet at the close, it shrinks: fading the
  closing neutral favorite was 52.0% in 2026 and 57.5% in 2027.

## What the market does (descriptive, not bet rules)

- **The close gets sharper all season.** Average spread miss: Nov 9.54, Dec 8.99, Jan 8.59, Feb 8.53,
  Mar 8.50. Totals: Nov 13.96 → Mar 12.80. DraftKings moves its November spreads 1.65 pts on average
  (73% of games move), February 0.89 (61%).
- **Moves don't overshoot and don't lag.** The side the spread moved toward covers the close
  47-52% at every move size in both seasons (e.g. 4+ pt moves: 49.7% n=159, 48.1% n=162). Betting
  the move at the close is break-even minus juice. Fading it is too. At the open the moved-to
  side covers 53-70%, which is just hindsight: the move is information you don't have yet.
- **Total moves:** betting with a 2+ point total move at the close went 48.6-51.2%. Nothing there.
- **Juice:** in the 405 games where DK's closing spread price was lopsided, the dearer side covered
  more often than its no-vig price implied in one direction but not the other (n≈200 each). That's noise.
- **Key numbers:** DraftKings posts every spread on the half-point. Consensus closes at exactly
  -3 or around -7 show nothing (50.0-50.7% on explore).
- Home dogs (50.6%, n=6,003), big home favorites, road favorites, Saturday road favorites, and
  November/March splits are all within ±1.5 points of 50% on explore. These are dead.

## Takeaways in plain words

1. **The schedule is priced.** Rest, back-to-backs, 3-in-5, layoffs, road trips, homestands,
   letdown, lookahead, sandwich and revenge spots all land at 48-53% and flip between eras. 2 of 9
   explore winners held, and luck alone predicts 2.0. Of the two, the back-to-back fade has only
   76 explore bets, so it is noise. Don't build a schedule model for spreads.
2. **The one schedule-shaped idea that keeps working is about the market, not fatigue:** teams that
   have failed to cover 4+ straight are underpriced next time, by about 1 point. It's positive in
   11 of 11 seasons and strongest when the team is a dog. The likely reason: books shade lines toward
   recent ATS form because the public bets it. The edge is small, about 53-54%. That only beats
   break-even at reduced juice, or combined with another edge.
3. **DraftKings' openers misprice neutral-site holiday-tournament favorites.** Fading them at the
   opener went 56% in both seasons, with the line moving our way 1.5 points. It's the strongest
   finding here (q=0.02, 318 holdout bets, positive CLV). It needs the opener, though. By an hour or
   two before tip most of it is gone in 2026 and some of it in 2027. Waiting for March data will
   tell us whether it's an MTE-only thing.
4. **Lopsided opening juice is a tell.** When DK opens one side at -120 or worse and the other at
   -105 or better, the dear side covered 53% / 59% at the open, +7.9% at real prices. The
   samples are small (270/143), so this is the third lead, not a strategy.
5. Totals: no situational total survived. Very low totals (≤125) going over is real on the
   consensus seasons (55.5%, n=842, q=0.05) but now almost never happens (13 holdout games), since
   scoring went up after 2020.
6. **Data:** pre-2026 neutral-site spreads are about one-fifth sign-flipped. This killed several
   false "fade the favorite" edges and will fool any study that doesn't filter them.

## Candidate strategies (for the betting desk to paper-trade, not to stake yet)

| # | Rule | Line to take | Evidence | Status |
|---|---|---|---|---|
| 1 | **Neutral-site MTE dog:** in Nov-Dec neutral-site games, bet the team DraftKings opens as the underdog | the opener, or the first number posted the day before; skip if the line has already moved 1.5+ toward the dog | 56.3% (554) → 56.0% (318), CLV +1.6, +6.3% at price | strongest lead; paper-trade Nov-Dec 2027 and March |
| 2 | **ATS-skid dog:** back a team that has failed to cover its last 4+ games when it's an underdog | pregame or close | 54.2% (1,370) → 52.1% (265) → 54.5% (288); every season ≥50% | small edge; use as a tiebreaker or a +0.5 pt adjustment, not a standalone bet at -110 |
| 3 | **Opening juice tell:** when one side opens at -120 or worse and the other at -105 or better, bet the dear side at the open | the opener | 53.3% (270) → 59.4% (143), +7.9% at price | thin; track |
| 4 | **Combined:** rule 1 or 3 plus rule 2 on the same team | the opener | not tested as a unit (too few games) | idea |

What *not* to do: fade back-to-back teams, back rested teams, fade layoff teams at home, bet
revenge, chase or fade line moves at the close, bet home dogs blindly. All tested, all dead.

**Verdict:** keep watching. One promotable lead: the neutral-site opener (rule 1). It meets the
protocol bar: holdout 318 bets (above the 200 needed, but just above "under ~300 is noise"), positive
CLV and a reason to exist. It needs March 2027 before a hand-off. The ATS-skid result is
real-looking but small. Everything else is dead or thin. 1,388 rules were tried in total
(situations 110 + March 10 + totals 52 + pairs 1,096 + market 66 + 4 + 36 + 14).

**Overlap:** `lab/studies/schedule.py` (on main) audits rest for 2027. This study covers rest
across 2015-2027 and agrees that rest isn't an edge.

**Hand-off:** none yet. Suggested issues for the lead to open: `div:data` for the neutral-site sign flips;
`div:betting` to paper-trade rules 1-3.
