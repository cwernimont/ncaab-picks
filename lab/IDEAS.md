# Ideas backlog

Hypotheses waiting for data. Add new ones at the bottom; move each to `findings/`
when it's been studied. Each needs a reason the market might misprice it.

**What's open is on GitHub** (label [`study`](https://github.com/cwernimont/ncaab-picks/issues?q=is%3Aopen+label%3Astudy)). This file is the
register: what was going to be tested, written before the run, and what came of it. Filed 2026-12-23 from the ideas and findings here:

- [#72](https://github.com/cwernimont/ncaab-picks/issues/72) Compare notes: our lab against the NBA lab and the live record
- [#73](https://github.com/cwernimont/ncaab-picks/issues/73) Scout outside research for new ideas
- [#78](https://github.com/cwernimont/ncaab-picks/issues/78) Read the card at 60 and 120 live bets
- [#79](https://github.com/cwernimont/ncaab-picks/issues/79) Read the predicted-move paper test at 120 bets
- [#80](https://github.com/cwernimont/ncaab-picks/issues/80) Read the forward test: does the model agreeing make a rule's bet better?
- [#81](https://github.com/cwernimont/ncaab-picks/issues/81) Read the January test: fade a team whose key player sat last game
- [#82](https://github.com/cwernimont/ncaab-picks/issues/82) March 2027: grade the tournament leads
- [#83](https://github.com/cwernimont/ncaab-picks/issues/83) Re-grade the outlier board on fresh 2027 games
- [#84](https://github.com/cwernimont/ncaab-picks/issues/84) Test the two leftover rating leads on fresh games
- [#85](https://github.com/cwernimont/ncaab-picks/issues/85) Look again at opening moneylines we expect to shorten
- [#87](https://github.com/cwernimont/ncaab-picks/issues/87) Study: do openers miss more on teams with a new roster or coach?
- [#92](https://github.com/cwernimont/ncaab-picks/issues/92) Study: do our live opener bets move less than the replay said?
- [#97](https://github.com/cwernimont/ncaab-picks/issues/97) Study: which openers go up before we look, and are they worth betting?
- [#108](https://github.com/cwernimont/ncaab-picks/issues/108) Study: does the market number want a 40-day memory, not 20?
- [#149](https://github.com/cwernimont/ncaab-picks/issues/149) Study: how long does a higher-confidence number last? Waits for 60 such bets

| Idea | Why the market might miss it | Market | Status |
|---|---|---|---|
| Tempo mismatch → under | Lines use average pace; the slow team may control tempo | total | dead: 49.9% of 2,762 (2026-12-23-issue-queue.md) |
| Line moved toward the model → bet it | Sharp money agreeing with us is confirmation | both | studied: `findings/2026-12-18-betting-strategy.md` (2027 +7.4%, n=115; keep watching) |
| Line moved against the model → skip | Likely injury/news we don't have | both | studied: same file (−5.1% / −12.3%; ~75% of close picks; bet early instead) |
| Early season (Nov–Dec) vs conference play | Preseason priors in ratings vs market adjusting faster | both | studied: `findings/2026-12-19-edge-portfolio.md` (early-season prior lag) |
| Rest / back-to-backs / long road trips | Ratings ignore fatigue and travel | spread | dead: `findings/2026-12-18-situations-and-market.md` |
| After a big upset win / blowout loss | Public overreacts to the last result | spread | no edge: `findings/2026-12-18-situations-and-market.md` |
| 3-point reliance for underdogs | High 3PA rate = high variance; helps dogs cover big numbers | spread | dead: 52.7% of 2,369, no better than chance (2026-12-23-issue-queue.md) |
| Defense-first weighting (55/45) | Defense may travel better (neutral sites, March) | spread | studied: `findings/2026-12-19-rubric-walkforward.md` |
| Free-throw rate vs foul-prone defense | Late-game fouling inflates totals | total | no edge: in the outlier hunt (`x_ftr`), `findings/2026-12-18-outlier-hunt.md` |
| Conference tournaments and March rounds | Round-specific ATS tendencies (see the March issue) | both | see #6 study below |
| Mid-major totals | Books may set less-watched games less precisely | total | studied: `findings/2026-12-19-edge-portfolio.md` |
| Schedule spots: rest edge, back-to-back, 3-in-5, layoffs, road trips, homestands | Ratings average over the season; fatigue, rust and travel are game-specific | spread, total | `lab/studies/situations.py` |
| Letdown / bounce-back: after upset wins, blowouts, OT, blown leads, comebacks, technicals | Public and books overweight the last result | spread | `situations.py` |
| Last-game shooting luck (3P and FT makes vs norm) | Margins driven by luck move power ratings and lines | spread, total | `situations.py` |
| Lookahead / sandwich games (strong opponent next) | Teams overlook weak opponents; ratings don't know the schedule | spread | `situations.py` |
| Revenge and rematches (2nd/3rd meeting) | Market anchors on the first meeting | spread, total | `situations.py` |
| Pairs of spots on the same team (e.g. ATS skid AND a dog) | Fatigue/overreaction may only bite in combination | spread | `situations.py --pairs` |
| Line shapes: big favs, home dogs, key numbers, neutral favs, extreme totals | Public money on favorites and overs; books shade, not fix | spread, total | `lab/studies/market_behavior.py` |
| Open-to-close moves overshoot; moves toward the dog; juice shading | Books move on money, not only information | spread, total | `market_behavior.py` (DraftKings seasons only) |
| Outlier hunt: every box-score oddity as a rule (`lab/scan.py`) | Books price ratings, injuries and money; nobody prices technical fouls, collapse habits, paint-vs-blocks matchups or vig skew. If any oddity carries information the line lacks, a blind scan finds it; placebos say how often noise looks the same | both | studied: `findings/2026-12-18-outlier-hunt.md` |
| Opponent FT% / 3P% luck (`luck_pts_d`) | Points a defense "earned" from opponents missing free throws are luck; records and power ratings soak it up, the line may too | both | in the outlier hunt |
| Collapse index (largest lead minus final margin) | Teams that build leads and give them back look worse in margin than in control of games; or they're soft late | spread | in the outlier hunt |
| Paint share x opponent block rate | Paint-heavy offense into a shot-blocking defense; ratings average both away | both | in the outlier hunt |
| Vig skew (price shading at the close) | Books shade the price toward where sharp money is before they move the number | both | in the outlier hunt (2026+ only) |
| Revenge / rematch (`prev_margin`, `prev_cover`) | Public remembers the first meeting's score; the line may overreact to it | spread | in the outlier hunt |
| Wild weights: random heavy-weight blends of top features | Owner's ask: find combinations nobody else would try; graded out of sample to see how fast luck fades | both | in the outlier hunt |

### NCAA tournament (#6)

Test 2022 and 2023 first, reserve 2026 as holdout. The 2024 and 2025
summaries lack consistent lines. Neutral floors may depress first-round
scoring. Short turnaround may amplify overreaction to round-of-64 games
in round-of-32 spreads. Test whether the market underprices remaining
favorites in the Elite Eight (seeds 2 through 4), semifinals and final.
Use seeds for retrospective grouping only.

### Edge portfolio (#12), pre-registered 2026-12-19 before any run (`lab/studies/edge_portfolio.py`)

Protocol for every row below: **walk-forward by season.** Each test season (2016-2023, 2026,
2027) is graded with a side and threshold chosen only from earlier seasons; 2024-25 have no
lines. Reported: per-season record, share of test seasons above 52.38%, pooled one-sided binomial
p vs 52.38%, BH q across every family and lead tried here. Real DraftKings prices in 2026-27,
-110 before. Opening-line rules (2026-27 only) get one walk-forward step (2026 → 2027) plus a
month-by-month record. Bad DraftKings opens are blanked (`strategy_replay.bad_open`); pre-2026
neutral spreads are skipped. A family "survives" if pooled p < 0.05, ≥ 60% of test seasons
above break-even, and the last test season (2027) is not below 50%.

| Idea | Why the market might miss it | Market | Status |
|---|---|---|---|
| **Low-attention conference totals** (MAAC, NEC, Summit, Big South and the walk-forward-chosen conference sides). Mechanism checks: is the over/under bias explained by the total vs the teams' scoring averages, by pace, by 3PA variance? Plus: does the *model's* total side do better in low-attention conferences (outside the top 8 leagues) than in high-profile ones? | Little money and little attention: the book sets these from season averages and moves them on small limits, so a systematic shade survives | total | studied: `findings/2026-12-19-edge-portfolio.md` |
| **Stale DraftKings opener in low-liquidity games:** bet the model side at the open when the model-vs-open gap is 3+ and both teams are outside the top 100 of our ratings; compare with high-profile games | DK opens hundreds of small games at once off a generic number; the first sharp limit bet fixes it, so the opener in obscure games carries more error than the opener in big games | both | studied: `findings/2026-12-19-edge-portfolio.md` |
| **Early-season prior lag:** the side whose current rating has risen most above its preseason prior (rating minus prior, home minus away), Nov-Dec only | The market leans on last season and preseason narrative; our ratings update from box scores. Expect: back the risers | spread | studied: `findings/2026-12-19-edge-portfolio.md` |
| **3PT / FT / TO luck:** fade the side whose defense has been luckiest (opponents' 3P% and FT% below normal, `luck_pts_d`), fade hot 3P% offenses; totals: both defenses lucky → over | Results and records soak up shooting luck that doesn't repeat; power ratings built on margins do too | both | studied: `findings/2026-12-19-edge-portfolio.md` |
| **Big home underdogs:** home dog of k+ (k chosen walk-forward from 7, 10, 12, 15) | Public money and books' shading favor the big favorite; the home floor is under-weighted for bad teams | spread | studied: `findings/2026-12-19-edge-portfolio.md` |
| **Totals after extreme-pace games:** both teams' last game was 6+ possessions above their own average pace (or the last game's total beat its line by 15+) → under | The total gets nudged by the last box score's pace, which is mostly noise | total | studied: `findings/2026-12-19-edge-portfolio.md` |
| **Last-5 vs season form:** the side whose last-5 efficiency margin diverges most from its season margin (side fit walk-forward) | Either the market chases recent form (fade) or lags real change (back); the walk-forward decides which and checks it repeats | spread | studied: `findings/2026-12-19-edge-portfolio.md` |
| **Portfolio:** union of the survivors (one bet per game per market, per-rule cap) and an L2 logistic stack of every lead's signal, fit walk-forward | Small independent edges add up where none clears the vig alone | both | studied: `findings/2026-12-19-edge-portfolio.md` |

### March, all seasons with lines (#6, 2026-12-19)

Written before the 2015-2023 + 2026 run. The 2022-23 pass graded only 126 games, at
consensus closes nobody had checked for sign flips. The new run re-derives each pre-2026
neutral-site close's favorite from the ESPN summary's moneylines (`lab/studies/march_data.py`).

| Idea | Why the market might miss it | Market | Status |
|---|---|---|---|
| NCAA R64 unders; E8 2-4 seed favorites; F4/final favorites | The 2022-23 round tendencies from #6, now on 8 seasons | both | dead: `findings/2026-12-19-march.md` |
| Fade conference-tournament favorites (55.2%, n=268, DK 2026) | Public backs the name brand in a short, televised week; formed on 2026, so 2015-2023 is an unseen test | spread | dead, reversed on 2015-23 (47.3%, n=2,204) |
| Back a conf-tourney team on its 2nd+ straight day vs a rested opponent (54.2%, n=118, DK 2026) | Books shade toward the rested bye team; fatigue is smaller than the public thinks | spread | dead, reversed on 2015-23 (46.9%, n=618) |
| Campus-site conf-tourney home teams vs neutral-site "home" (higher seed) | Home floor in a tournament game may be worth more than a regular game (crowd, travel for the visitor on short notice) | spread | campus home 52.2% → 68.8% (32): thin; neutral home 51.3% → 45.5%: dead |
| Model in March: our neutral projection vs result, totals vs pace | HCA is already 0 at neutral sites; tournament pace may slow (scouting, nerves, TV timeouts) so totals built from season tempo run high | both | neutral totals 2-3 pts below the model (priced by the close); both-tired conf-tourney under THIN 55.2% → 66.0% (53) |
| Seed as an input beyond efficiency | Seeding committee uses résumé; if seed predicts the cover after the line, the market over- or under-weights résumé | spread | dead: +0.04 ±0.12 pts per seed line (n=565) |

### Rubric walk-forward (#8, 2026-12-19)

| Idea | Why the market might miss it | Market | Status |
|---|---|---|---|
| Rubric vs power-rank disagreements, weights chosen walk-forward on earlier seasons | Lines anchor on power ratings (AdjEM); a four-factor percentile blend ranks teams differently, and a weighting that tracked covers in past seasons may keep doing so | spread | keep watching: 53.4% (1,607) on 2026-27, `findings/2026-12-19-rubric-walkforward.md` |

### Line movement (2026-12-19)

Written before the study. Every opener rule that wins does so because DraftKings' line later moves
toward our side (`findings/2026-12-19-edge-rules.md`), so predict the open→close move directly.

| Idea | Why the market might miss it | Market | Status |
|---|---|---|---|
| Predict the signed open→close move toward the edge model's side from what's known at the open (edge gap, opener juice and skew, spread/total size, attention: power conference, top-25, brand programs, weekday, slate size, season day, ATS streaks, efficiency vs four-factor disagreement); bet the open when the predicted move is big | The opener is hung off a generic number and fixed by limit-capped sharp money. Which openers get fixed is predictable: low-attention games with big gaps move most, high-attention games carry public money that moves against the number | both | keep watching: the move is predictable (holdout corr 0.33 vs 0.21) but bets barely improve; the opener has our efficiency number, so gap-rule bets driven by the luck/four-factor part win (spreads 64.7%, n=119): `findings/2026-12-19-line-movement.md` |

### Availability: the #5 phantom edge (2026-12-19, `lab/studies/availability.py`)

Written before the run. Our ratings come from team box scores and never see who is playing.
ESPN's summary keeps per-player minutes for finished games (`boxscore.players`), so for 2026
and 2027 each team-game gets: each player's season-to-date minutes share (earlier games only),
**missing minutes** (share of the team's usual minutes from players who sat or played under
half their usual minutes) and **key out** (a top-2 minutes player, 3+ games in, sat). Known
pre-game injury lists are tested only if ESPN carries them for college games.
Signed to the model's side: "our side's team" vs "the opponent". Pre-set thresholds, not tuned:
missing minutes 25%+, key out as defined. Walk-forward rules = the shadow book's
`edge-spread-open` (gap 3+) and `edge-total-open` (gap 4+) at DraftKings' open and prices.

| Idea | Why the market might miss it | Market | Status |
|---|---|---|---|
| Key player out in the **previous** game on the model's side → the open→close line moves against the model (expected: yes, the move the model calls an edge is the market pricing the absence) | Our ratings average the season; the book adjusts for the absence (often only once news is confirmed, i.e. after the open), so our model-vs-open gap is partly a phantom | both | yes, small: −0.31 vs −0.63 pts toward the model (n=216): `findings/2026-12-19-availability.md` |
| Drop edge-rule bets when the model's side had a key player out last game (expected: kept bets win more, dropped ones lose) | Same: a gap caused by an absence the ratings don't see is not an edge | both | dead: the dropped bets won 60.0% (35) spreads, 61.5% (91) totals |
| Fade the side **against** an absence: the model's side faces an opponent missing a key player last game (expected: no effect, or the market overreacts) | The public and the book may over-move on a name; ratings that average the season may be closer to the truth | both | nothing (n=17) |
| Oracle bound: the key player actually sits **this** game (ex post, not bettable) | Measures the most a perfect injury feed could add; if this is small, no injury source is worth building | both | dead: 59.3% (27) vs 58.3% with the player in; ESPN has no college injury data anyway |
| Fade the team whose key player sat its previous game (found post hoc) | A team in turmoil (suspension, discipline, a star sitting) is overrated by ratings and line alike | spread | keep watching: 56.9% (536) at the open, Jan–Mar 2026 only; forward test 2027-01-01 on pre-registered in the findings |
| Under at the open after a key player sat (either team) | Absences cut scoring more than the opener allows | total | keep watching: 53.5% (550), both seasons above break-even; same forward test |

### Free-throw weight in possessions (#12), pre-registered 2026-12-22 before any run (`lab/studies/ft_weight.py`)

The last untested lead in #12. Possessions count 0.475 of every free throw as ending one. Weights 0.40,
0.44, 0.475 and 0.51, priors rebuilt at each; the plain efficiency projection is graded on margin and
total error. Tuned on 2019-2023, checked once on 2024-2027. Expected: too small to matter, since the
same weight sits in both efficiency and pace and mostly cancels. Adopt only if both errors improve on both sets.

Result: dead, `findings/2026-12-22-ft-weight.md`.

### Does the model's agreement make a rule's bet better? Pre-registered 2026-12-22 before any run (`lab/studies/agreement.py`)

The Today tab prints "Model agrees by N" beside each paper pick. Nobody has tested whether it means anything.
Model rules bet the model's side by construction, so only **model-free rules** can answer. The largest, `dk-dog-10-open`, made 44 of 62 candidate bets on 2026-12-22.

- **Agreement** = points the calibrated edge projection (coefficients fit on earlier seasons only) sits toward the
  bet's side, measured from the number bet, as the page prints it. Agrees: above 0.05. Disagrees: below -0.05.
- **Explore**: every model-free rule bet at the consensus close, spreads 2017-2023, totals 2018-2023. The opener rules move to the close
  here because no older openers exist, so this tests agreement, not the rules.
- **Confirm**, looked at once: 2026-2027, opener rules at DraftKings' opener with evening-before information,
  close rules at the close. Some rules were found on 2026, so their level there flatters them; the *difference*
  between agree and disagree is the test.
- **Primary tests**: (1) `dk-dog-10-open` alone, (2) all model-free spread bets, (3) all model-free total bets, one bet per game, market and side.
- **Pass** = agree wins more often than disagree on explore (one-sided p < 0.05) and again on confirm, *and* the
  agree side beats its break-even on both. A pass becomes a proposed filter on the paper book. A fail means the page
  must say the note is only information, and must not rank picks by it.
- Secondary, descriptive only: agreement of 1+, 2+ and 3+ points; each rule alone.

Result: `findings/2026-12-22-agreement.md`. A real gap that fails the bar; forward test running.

### What is the line move worth? Pre-registered 2026-12-22 before any run (`lab/studies/clv_value.py`)

The promotion bar asks that closing-line value be *above zero*. DraftKings' cut costs about 4.5% a bet, so a rule can beat
the close by a hair on every bet and still lose. And wins and losses are so noisy that a verdict takes hundreds of
bets. If the closing line is fair, each bet's expected profit can be read from how far the line moved: price our
number at the close's own odds. That is a far steadier measure than whether the bet won.

- **Expected profit of a bet** = our line and price, valued with a normal curve centred where the close (with its cut
  taken out) puts it. The curve's width comes from results minus closes in seasons **before** 2026.
- **Is the close fair after a move?** Every 2026-27 game whose line moved, on the side it moved toward, whatever any rule said:
  1. at the close, that side wins as often as the close's odds say;
  2. at the opener, its real profit matches the expected profit.
  Each market passes if both differences are inside two standard errors (days resampled whole). If either fails, expected
  profit for that market is not used to judge anything.
- **Then each opener rule**, evening information: expected ROI with a 95% range by whole days, beside its real ROI,
  and the same bets made at the close. A rule *pays for the cut* if the range is above zero in 2026 and in 2027.
- **How long a late bettor has**: the model rules re-fired at a line 25%, 50% and 75% of the way to the close, with only that line known.
  The last share whose expected ROI range is above zero is how late a bet still makes sense.
- Expected: spreads and totals both pass; the luck rules pay for the cut; the big-underdog rules, whose move is under a third of a
  point, do not.

What it can change: what the page shows, and a proposal to the owner for the bar. No setting changes by itself.

**Second step, written after the first run and before this one.** The first run found opener rules whose move does not
pay for the cut while their record looks good. Then the profit has to come from the close being wrong too, and older
seasons can test that: bet each such rule's side at the consensus close before 2026 (model-free rules; flagged lines
dropped; -110). A rule with neither a move that pays in both seasons nor a record above 52.38% at those old closes has no evidence left
beyond the seasons it was found on: it goes to **watch**. Also measured: how much of the day's move is done 15, 30, 60
and 120 minutes after the first quote, from our own quote history. Since 2026 every DraftKings line ends in .5, so the
part-way lines are snapped to those.

**Done 2026-12-22** (`findings/2026-12-22-clv-value.md`): spreads pass the fairness test, totals fail on the kind side. Only
`edge-luck-spread-open` pays for the cut in both seasons (+4.5%). Both dog rules lose on the move and at the old closes: watch.

### Bet the predicted move. Pre-registered 2026-12-22 before any run (`lab/studies/predicted_move.py`)

The opener rules bet a fixed gap, whatever the price, and most of their moves don't pay for the cut. The clv-value study
gave a measure about 70 times steadier than results. So predict each game's move from what is known when the opener
posts, turn it into expected profit at the real price, and bet only when that is positive.

- **Prediction:** ridge regression (penalty 50, standardized inputs) of the open-to-close move, signed toward home or over. Inputs, all
  from the evening before: the efficiency model's gap to the opener, what the edge model adds to it (3-point luck, four factors, totals terms),
  both again from January on, DraftKings' opening price lean, the line itself, and a constant. One model per market.
- **Walk-forward:** refit every day on earlier days only (2026, then 2027), starting after 400 games. No game grades a fit it was in.
- **Bet:** the side whose predicted worth is above zero: our number and price valued at the predicted close at -110, inside the
  desk's guardrails. **Main test: cut 0.** Cuts of 1%, 2% and 3% are shown, not chosen from.
- **Pays:** the expected-ROI range (95%, whole days) is above zero in 2026 and in 2027. A market whose close failed the fairness
  test is reported the same way but is a rough guide.
- **Beats what we have** if it also makes more expected units a week than today's opener rules for that market together (one bet a game).
- 2027 is not clean: the line-movement and luck studies have looked at both seasons. So whatever passes joins the paper book on **watch** and
  only forward bets can raise it. If nothing passes, nothing changes.
- Expected: spreads pay with more bets than the luck rule; totals look better still.

**Done 2026-12-22** (`findings/2026-12-22-predicted-move.md`): fails, narrowly on spreads (2027 alone: +1.2% [-0.3%, +3.0%]). The
stricter spread cuts pass in both seasons but weren't the test. Lead: a forward paper test of predicted worth above 2%.

### Forward paper test: spreads worth 2%+ by their predicted move. Pre-registered 2026-12-22, before its first bet

Rule `predicted-move-spread-open` (watch). The replay picked the 2% cut after the main test failed, so its past numbers prove nothing;
the rule can't fire on a game its fit has seen, and only paper bets from 2026-12-23 on count.

- **Frozen:** one fit on the 6,199 openers through 2026-12-21, and the 2% cut. Changing either is a new rule with a new id and a new count.
- **Passes** on the normal bar for a rule with a short history: 120 moves with both CLV and worth above zero over their whole 95% range, and
  400 bets with a profit. The frozen fit makes about 15 bets a week in the replay, so the first check comes in mid-February.
- **Dies** (retired) if at 120 moves its expected ROI is below zero. Between the two, it keeps running to 400.
- Also read then: does it add bets the luck rule doesn't already make, and do those pay on their own?
- Expected: worth of +1% to +2%, below the replay's +3.1%, because the cut was picked on those games.

### Can luck pass the promotion bar? Pre-registered 2026-12-22 before any run (`lab/studies/bar_race.py`)

`promotion_bar` covers the daily look, but not the newer `worth` check, bets that move together within a day, or a book of 28 rules racing at once.

- Resample whole days of `edge-luck-total-open`'s replay bets, shifted to a chosen true worth (-3%, 0, +1.5%, +3%, +5%). Results are drawn from the chance each worth implies.
  Read the live `promotion()` after every day.
- **Reported:** the share of rules that are ever `ready` within 1,000 bets, how many bets that takes, and the chance that at least one of 28 worthless (0%) rules gets there.
- **The bar is fine** if one break-even rule passes 5% of the time or less. If not, propose the cheapest stricter bar that gets there; changing it is the owner's call.
- Expected: the clustering makes the 95% range too narrow, so break-even rules pass more than 5% of the time. Rules at -3% never do.

**Done 2026-12-22** (`findings/2026-12-22-bar-race.md`): break-even rules pass 9.4% of the time, over the 5% limit. A 99% range gives 3.4% at almost no
cost to real edges. Proposed to the owner.

### Do college totals follow the league's scoring? Pre-registered 2026-12-23 before any run (`lab/studies/league_level.py`, #57)

The NBA desk's totals improved when they followed the league's current scoring and their own recent misses (nba-picks `lab/findings/2026-12-23-league-level.md`).
Evidence doesn't cross sports. Two reasons to expect less here: our college total leans only about 5% on a fixed number (the NBA's leaned 17%), and before
betting it is already scaled to each day's lines.

- **Versions**, known the morning of the game, none using a line: *recent misses* (the average miss of this season's earlier games from day 14 on, half-life 3, 5, 10, 20
  or 40 days, shrunk as if 50, 100, 200 or 400 games had missed by nothing), *league center* (pull toward the league's own rated scoring instead of a fixed number), and *both*.
- **Choice:** lowest squared error on 2016-2023, each season graded by a fit on the other seven. The live formula is in the contest; if it wins, the idea is dead and later seasons stay closed.
- **Test 1, the projection:** the chosen version, fit on 2016-2023, against the live formula with the same fit, on 2024-2027. It passes if its squared error is lower in at least 3 of the 4
  seasons and the 95% range of the overall change (whole days resampled) is **wholly below zero**. That is stricter than the NBA's test because six candidate rules read this
  projection. A pass changes the projection only; those rules keep the total they were tested on.
- **Test 2, the bet:** `edge-total-open` and `edge-luck-total-open` as the replay bets them (evening-before information, scaled to the slate), with the old total and the new one.
  A new-total version joins the paper book on **watch** only if its expected-ROI range is above zero in 2026 and in 2027 and its expected ROI beats the old one's in both.
- **Seen before:** overall error by period and the replay records of both rules. The season-by-season bias of these totals was not looked at for this registration.
- Expected: recent misses win the choice by a little, Test 1 is close, and Test 2 changes almost nothing.

**Done 2026-12-23** (`findings/2026-12-23-league-level.md`): dead. Fails both tests; the college total had almost no league-wide miss to fix.

### Moneylines: the same bet, a better price? Pre-registered 2026-12-23 before any price was fetched (`lab/studies/moneylines.py`, #47)

DraftKings posts a moneyline beside every spread. If it sets the moneyline with less care, or moves it later, two things could pay:
a spread rule's side could be better value as a moneyline, and an opening moneyline that disagrees with its own spread could be wrong.

- **Data:** DraftKings' opening and closing moneylines from ESPN's game summaries, every DraftKings game of 2026 and 2027 through 2026-12-21, joined to the opener
  replay (evening-before information, flagged lines out). Only sides priced -500 to +500 at the opener with both prices posted at the open and the close.
- **What a bet is worth:** the closing moneyline with the cut taken out by the power method (it takes more from longshots, which books are known to overprice), as a chance to win;
  the bet is valued at its opening price with that chance. Spreads keep `markets.value_at_close`. Ranges are 95%, whole days resampled.
- **Yardstick check first:** for the side whose moneyline shortened, real wins minus the close's chance, in 2026 and 2027 together. If its range leaves out zero, the tests
  below are only a rough guide and nothing can pass. Favorites and underdogs are printed apart.
- **Test A, the same side as a moneyline:** each bet of `edge-luck-spread-open` and of `edge-spread-open`, spread and moneyline worth paired. Passes for a rule if the moneyline
  is worth more by a range wholly above zero in 2026 and by a positive average in 2027, and the moneyline's own worth is above zero in both. The other spread rules are printed only.
- **Test B, the opener that disagrees with itself:** a curve from spread to win chance, fit on 2026 *closing* pairs, turns each opening spread (its two prices included) into a
  chance. Bet the opening moneyline wherever that chance makes it worth 2% or more. Passes if worth is above zero over its whole range in 2027 on 100+ bets, and above zero on average in 2026.
- **A pass** joins the paper book on **watch** and needs the data and grading work in #47 first. A fail on both closes #47 without adding columns nobody uses: ESPN keeps these prices.
- **Seen before:** the spread bets' own records and worth. No moneyline price or result has been looked at.
- Expected: A is close to zero (both prices come from one number, with a similar cut). B finds few bets.

**Done 2026-12-23** (`findings/2026-12-23-moneylines.md`): dead. Both tests fail, also with the cut split evenly. Bet the spread.

### Moneyline parlays: does stacking the right prices pay? Pre-registered 2026-12-23 before any result was looked at (`lab/studies/parlay_*.py`)

The owner's idea: a parlay of the right number of moneylines at the right prices may be worth more than the bets alone. For legs that don't affect each other, a
ticket's expected return is the product of its legs': (1 + e1)(1 + e2)... - 1. So stacking multiplies whatever a leg is worth, the book's cut included.
It can only pay in three ways: some prices are too long (a leg with e > 0), legs win together more than the book's multiplication assumes, or
the book pays extra (boosts). Each is tested. Same tests on both desks, judged per sport.

- **Data:** closing moneylines from ESPN's game summaries (`parlay_data`): ESPN's consensus 2018-2023, DraftKings 2026-27 (open too). Consensus is an average, not a
  counter: a profit seen only there is a lead, never a pass. Explore = 2018-2021, holdout = 2022, 2023, 2026, 2027, looked at once.
- **Scoring:** the average of every n-leg ticket a day allows, one side a game, days weighted by the tickets that share no leg; 95% ranges resample whole days.
- **Test A, price alone:** 12 price bands (`parlay_kit.BANDS`) x 1, 2, 3, 4, 5, 6, 8, 10 legs. The two bands with the best explore return on single legs go to the holdout.
  *Pass:* single-leg return above zero over its whole range in the holdout, and above zero on average at DraftKings alone.
- **Test B, picked legs:** (1) our walk-forward win chance makes the leg worth 0%, 2% or 5%; (2) favorites -150 to -500 our model likes by 2+ points more than the spread; (3) the
  consensus price beats the other providers' fair chance by 2%+; (4) opening legs whose price our model expects to shorten; (5) a few situations named before any run.
  Each rule keeps one setting, chosen on explore. DraftKings-only rules use 2026 as explore, 2027 as holdout. Same pass as A, with ranges widened for the number of rules carried.
- **Test C, legs that win together:** do a day's favorites win together more, or less, than independent games would? *Pass:* the real minus the independent win rate of pairs is
  above zero over its whole range in the holdout and bigger than two legs' cut.
- **Not a test, arithmetic:** what a ticket costs by band and legs, the boost needed to break even, and the swings and best stake of parlays against the same legs bet alone.
- **Expected:** A, B and C fail. Heavy favorites lose least per leg, so they look best and still lose more with every leg added. Boosts are the only plausible profit.
- **Seen before (NCAAB):** `findings/2026-12-23-moneylines.md`: DraftKings openers 2026-27 picked blind are worth -2.6% for favorites and -9.3% for underdogs, and spread-rule sides do worse as moneylines.

**Done 2026-12-23**: A, B and C fail (`findings/2026-12-23-parlay-{prices,picks,mechanics}.md`). The least bad range, -1000 or shorter, returned -0.7% (2,952) and -10.4% as a 10-leg ticket. Stacking multiplies the book's cut. The one paying case is a
book's own boost or refund (`findings/2026-12-23-parlay-boosts.md`, checked after the fact): a 30% boost on 3 near-even legs is worth about +10% from the prices, and made +11% [+7%, +14%] on real results (2,919 tickets), +13% at DraftKings (642).
- **Next:** opening moneylines our model expects to shorten were worth about +1.3% as single bets, gone a quarter of the way to the close. Look again after the 2027 season (300+ legs).

### Better power-ranking weights, and what a team's past seasons say. Pre-registered 2026-12-23 before any run (`lab/studies/team_history.py`, `lab/studies/rating_weights.py`)

The owner's idea: where teams finished in past years, and which way they were heading, should help rate them now. Today only last season's final rating
carries over, pulled toward average by one fixed share and counted as a fixed number of games. Older seasons, trends and late form are ignored.

- **Known at the time:** a game is projected only from games before its day. A setting or coefficient for season S uses seasons before S (test H) or explore seasons only (test W).
- **Baseline:** the live ratings and live margin and total formulas (`quant.model.edge`), same games. Explore: NBA 2019-2023, NCAAB 2018-2023. Holdout, looked at once: 2024-2027.
- **Test H, history.** The preseason rating becomes a prediction of this season's strength from: final ratings one to four years back (offense, defense, pace); finishing
  position (rank, win share); the trend over those years; form late in last season against the whole season; how far the team went in the postseason; the long-run level of the
  franchise or program, and for colleges its conference. NBA seasons without box scores (2016-2018) use ratings made from scores alone. Add one group at a time, keep it only if explore improves,
  then choose how many games the prior is worth. *Pass:* squared error of the margin is lower on the holdout over all games, lower in at least 3 of its 4 seasons, and the
  95% range (whole days resampled) for each season's first 60 days is wholly below zero.
- **Test W, weights.** In this order, one at a time from the live setting: how fast the prior fades and its size apart for offense, defense and pace; recency; damping of blowouts;
  shrinking the noisy parts of a game (3-point and free-throw luck) inside the rating; strength of schedule through the solver; home court. *Pass:* the one combination chosen
  on explore has lower squared error of the margin on the holdout, range wholly below zero, and lower in at least 3 of 4 seasons.
- **Both:** the total's error may not rise by a range wholly above zero. The projection is also set against closing lines (gap share) as a check on whether it knows anything the line doesn't.
- **A pass goes live** in the ratings, on that desk only, with the paper rules' records marked. A better rating is not by itself a bet that pays; that is tested apart.
- **Seen before:** `findings` on ratings baseline / own ratings, recency and model review: recency and prior size barely matter when moved together. Those grids included some holdout seasons.
- **Expected:** H helps a little for the first weeks and fades by January, more for colleges than for the NBA (rosters turn over, programs don't). W moves little.

**Done 2026-12-23**: H passes and is live (`findings/2026-12-23-team-history.md`: margin -3.04 [-4.17, -2.06] over 19,291 games, first 60 days -6.5). The betting rules keep the old ratings: on the new ones their opener bets are worth 13 units less. W fails (`findings/2026-12-23-rating-weights.md`: -0.19
[-0.47, +0.08]), so the college weights stay.
- **Next:** `HCA_EFF` 0.011 with free-throw luck in the ratings, and a lighter pace prior, on games from 2026-12-23 on, on top of the new prior.

### A card one bankroll can carry. Pre-registered 2026-12-23 before any run (`lab/studies/card.py`)

The owner's worry: the paper book makes far more bets than a $100 unit can follow, and a cold streak would end the bankroll. It counts one bet once per rule
that made it, so its record is also not a record anyone could have. Known when this was written: the five-day forward book (223-185, +17.4) is 272 distinct bets, 144-128, +3.3.

- **Data:** DraftKings openers 2026 and 2027, evening information, walk-forward model (`honest_opener.open_bets`). 2026 is explore, 2027 is looked at once. Both seasons were
  already used to find the rules, so this can compare cards; it can't prove any of them wins.
- **Cards:** (1) every opener rule, every row, as the page counts; (2) every opener rule, one bet a game and market, opposite sides skipped; (3) the six candidate rules, the same way;
  (4) the two luck rules; (5) the two luck rules, one bet a game. Then a daily limit of 1, 2, 3, 5 and 8 on cards 3 and 4.
- **A limit works in the order prices appear.** Nobody can pick the best bets of a night before the night is over, so a limit takes a random order (200 draws), not the biggest gap.
- **Risk:** 10,000 seasons made by resampling whole days, at the measured edge, at half of it, and at none (wins turned into losses at random until the return matches). Report bets a week,
  worst drawdown (median, 95th percentile), longest losing run, chance of a losing season, and the bankroll that keeps the 95th percentile drawdown at half edge under 25%.
- **Streaks:** does a card do better the day after a good day than after a bad one? And does betting 1% of the current bankroll beat a flat unit on drawdown for the same average return?
- **Pass:** a smaller card replaces the full book as the headline if its bets are worth more after the cut (`worth`) with a 95% range above zero in *both* seasons, its return beats
  break-even in both, and its 95th percentile drawdown at half edge is at most half that of card 2. Among cards that pass, take the one with the smallest drawdown that still makes 90+ bets a season.
- **Expected:** cards 4 and 5 pass, daily limits cut risk only by cutting bets, streaks carry nothing.

**Done 2026-12-23** (`findings/2026-12-23-card.md`): the two luck rules at most 3 a day pass with the smallest drawdown (28 units in a bad season at half edge, 118 for the full book). The six candidates fail on 2027 worth.
Streaks repeat in no card. The first run drew each limit once in the risk table, which was too noisy; the final run averages all 200 draws.
- **Next:** read the forward card at 60 and 120 bets. Nothing about it changes before then.

### Does the market remember what it said? Pre-registered 2026-12-23 before any run (`lab/studies/market_memory.py`)

Every study so far compares the line with our box-score ratings, which can't see injuries, lineups or trades. The closing line can. So rate the teams from
**past closing lines alone** (no scores, no box scores): the market's own last word on each team. If a new opener disagrees with that number, either there
is news, or the opener is off and will be corrected again.

- **Market number:** ridge ratings from this season's closing spreads (team strength plus home court, none at neutral sites) and closing totals (a level plus a part for each team).
  Recent games count more, and each season starts from a share of last season's final numbers where we have them. Flagged lines are dropped. A game is numbered only from
  closes dated before the evening its opener posts, and only once both teams have 3 lined games this season.
- **Settings** (half-life 10, 20, 40, 80 days or none; shrinkage 0.5, 1, 2 or 4 games; carry-over 0, 0.5 or 0.8), one set per market: lowest squared error predicting
  the next **closing line** in seasons through 2023. No opener and no result is used, so 2026-27 openers play no part in the choice.
- **Test A, the opener (main):** the predicted-move study with one more input, the market number's gap to the opener. Same walk-forward ridge, same guardrails, cut 0, with and without the
  new input on the same games. *Pays* if the expected-ROI range (95%, whole days) is above zero in 2026 and in 2027; where the close failed the fairness test, real ROI must also be
  above zero in both. *Helps* if the correlation with the real move is higher in both seasons.
- **Test B, the close:** when the consensus or DraftKings close sits 2, 3, 4 or 6+ points from the market number, does it overreact? Bet back toward the market number at the close, -110 where
  no price is saved. Threshold and side (back or follow) chosen on seasons through 2021; holdout 2022, 2023, 2026 and 2027 looked at once. *Passes* if explore wins 52.38%+ with one-sided p < 0.05
  against 50% and the holdout also beats 52.38% on 200+ bets.
- Shown only: each market's gap alone against the move, by size.
- **Seen before:** 2026-27 openers and closes have been read by several opener studies, never this input. A pass joins the paper book on **watch**, nothing more.
- **Expected:** A helps the correlation, more in the NBA (where who plays drives the move) than in college, and probably doesn't pay by itself. B fails.

**Done 2026-12-23** (`findings/2026-12-23-market-memory.md`): A passes on spreads (+2.0% [+1.4%, +2.5%], above zero in both seasons), totals miss by 0.2 points in 2027. B fails.

### Forward paper test: spreads by their predicted move, market number included. Pre-registered 2026-12-23, before its first bet

Rule `market-move-spread-open` (watch). Only paper bets on games from 2026-12-24 on count.

- **Frozen:** one fit on the 5,601 openers through 2026-12-22, the market number's settings, and cut 0. Changing any is a new rule with a new id and a new count.
- **Passes** on the normal bar for a rule with a short history: 120 moves with both CLV and worth above zero over their whole 99% range, and 400 bets with a profit.
- **Dies** (retired) if at 400 bets its expected ROI is below zero. The replay makes about 65 bets a week, so expect 400 by mid-February.
- Also read then: its worth beside `predicted-move-spread-open` on the same games, which says whether the market number earned its place.
- Expected: worth of +1% to +2%. It will bet far more often than the luck rule, for less each time.

### Repeat corrections: does DraftKings keep opening the same teams wrong? Pre-registered 2026-12-23 before any run (`lab/studies/repeat_moves.py`)

If a team's last few openers were all bet the same way, the opener may be slow to learn about that team, and the next one may be wrong the same way.
[The market-memory study](findings/2026-12-23-market-memory.md) asked what past *closes* say; this asks whether the *mistakes* repeat.

- **Input:** each team's average open-to-close move over its last 5 games with a trusted opener and close this season (3 at least), counted only from days before the evening the opener posts.
  Spreads: moves toward the team, home minus away. Totals: moves toward the over, both teams added.
- **Test (main), one per market:** the predicted-move study, cut 0, on the same games with and without this input. The baseline already holds the market number, so this must add to it.
- **Passes** only if all three hold: the expected-ROI range (95%, whole days) is above zero in 2026 and in 2027; the correlation with the real move is higher in both seasons; and the expected units it adds
  over the baseline have a range above zero. The third is new: in market-memory a shuffled input cleared the first bar 1 time in 12. Where the close failed the fairness test, real ROI must also be above zero in both.
- **Seen before:** these openers and moves have been read by several studies, never as a team's own history. A pass joins the paper book on **watch**, nothing more.
- **Expected:** a small gain on totals at best. The market number should already hold most of it.

**Done 2026-12-23** (`findings/2026-12-23-repeat-moves.md`): passes in both markets. On the paper book as `repeat-move-spread-open` and `repeat-move-total-open`, fits frozen, only games from 2026-12-24 on count. Read at 120 and 400 bets, #89.

- **Next:** rematches against the first meeting's close (#90) and teams new to the AP poll (#91).

### Four studies from the issue queue, pre-registered 2026-12-23 before any run (`lab/studies/issue_queue.py`)

One session, so four tests here and two on the NBA desk: six chances at a lucky pass. Lines are filtered by `lab/lines.py`, ranges are 95% with whole days
resampled, old consensus closes are graded at -110 and DraftKings lines at their real prices. 2027 runs through 2026-12-22. If explore fails, the holdout stays closed.

**Fast team against slow team (#74).** The slower team may set the tempo more often than an average of the two says, so the total is too high.
- Pace gap = the difference between the two teams' adjusted tempo that morning (our ratings, games from day 14 on). **The cut is 5 possessions**, the one written into
  `tempo_mismatch_totals.py` in the first week. Bet the under at the close. Gaps of 3 and 8 are shown, not chosen from.
- Explore 2018-2023, holdout 2026-2027. Passes if unders beat 52.38% on explore at one-sided p < 0.05, and again on 200+ holdout games.
- Seen before: the outlier hunt scanned the pace gap among hundreds of features and it did not reach its board. Expected: nothing.
- **Done 2026-12-23** (`findings/2026-12-23-issue-queue.md`): dead, 49.9% of 2,762 on explore. The holdout stayed closed.

**Underdogs that live on threes (#75).** Many threes mean bigger swings, which helps a team getting 10 or more.
- Underdogs of 10+ at the line bet, both teams with 5+ games. **Three-heavy** = the underdog's share of shots from three is in the top third of all teams with 5+ games that morning.
- Explore 2015-2023 closes. Holdout 2026-2027 closes, with the opener printed beside it.
- Passes if, on both sets, the three-heavy group beats 52.38% and its win rate is above the other underdogs' by a gap whose range is above zero.
- Expected: a small gap in the right direction that does not clear the bar. The cover is about the middle of the result, and bigger swings move the middle very little.
- **Done 2026-12-23** (same finding): dead, 52.7% of 2,369, +1.3 points [-1.2, +3.8] on other big underdogs. The holdout stayed closed.

**The luck totals at the close (#76).** `edge-luck-total-open`'s frozen pick (gap 4+, 1.5+ of it from luck, four factors and totals terms), made at the closing total with that morning's
ratings and the slate's closing scale. Coefficients come from earlier seasons only.
- First, as a check on the code, 2018-2023 must come out near the 54.3% of 1,326 found on 2026-12-22. That number is the reason for this test and counts for nothing.
- The test is 2026 and 2027 at DraftKings' closing prices. Passes if the return is above zero in each season and the two together beat their break-even at one-sided p < 0.05.
- Seen before: the same rule re-fired at a line three quarters of the way to the close, on these same games. So this is not a clean look, and a pass joins the paper book on **watch** only.
- Expected: about break-even. The move is gone by the close and only a small error in the close itself is left.
- **Done 2026-12-23** (same finding): dead, 47.6% of 286 at DraftKings' closes. The check gave 53.9% of 1,070, not 54.3% of 1,326: 232 of those bets were against other sites' projections (`findings/2026-12-23-site-lines.md`).

**Which three bets belong on the card? (#77).** The card takes the first three luck bets of a day. A higher bar for later spots keeps a place open for a better bet.
- Ten versions: the higher bar covers the third spot, or the second and third. It is one of: gap 1 or 2 points above the rule's own, or a luck part of 2.0, 2.5 or 3.0 points.
  The order of a day's bets is drawn at random 200 times, as in `card.py`, and every version sees the same orders.
- Choose the version with the highest worth a bet on 2026 among those keeping 90+ bets a season. Look at that one alone on 2027.
- Passes if its worth beats the live card's by a range above zero in 2026 and by a positive average in 2027. Even then it is a proposal to the owner: these seasons found the rules.
- Expected: worth rises a little with the gap, by less than can be told from noise.
- **Done 2026-12-23** (same finding): fails on 2027 (-0.31% [-2.96%, +2.14%]). The card is unchanged.

### Teams new to the AP poll (#91). Pre-registered 2026-12-23 before any run (`lab/studies/new_ranked.py`)

The poll says nothing the ratings didn't know, but it changes what the public sees beside a team's name.

- **Ranks:** the number ESPN's scoreboard showed beside each team that day. Only games before March 8, because tournament seeds appear in the same place.
- **Bet (one test):** at the close, against a team ranked now that was unranked in its previous game this season, and on a team unranked now that was ranked in its previous game. A game where these point at both sides is skipped.
- **Explore** 2016-2021, **holdout** 2022, 2023, 2026 and 2027, opened once and only if explore passes. Lines that are another site's projection (#88) are left out. -110 where no price is saved.
- **Passes** if explore beats 52.38% with one-sided p < 0.05 against 50%, and the holdout beats 52.38% on 200+ bets.
- **Checked first, no results:** polls come out on Mondays, so changes should first show Monday to Thursday. If they don't, the ranks aren't from that day and the study stops.
- **Shown only:** the two halves apart. **Expected:** fails; rankings are the most public thing in the sport.

**Done 2026-12-23** (`findings/2026-12-23-new-ranked.md`): dead, 49.8% of 846 on explore.

### New rosters and the opener (#87). Pre-registered 2026-12-23 before any run (`lab/studies/new_rosters.py`)

- **Returning minutes:** the share of a team's minutes last season played by players who appear in its first five games this season. The roster is public before the season; box scores are only how we read it. A game's number is the average of its two teams.
- **Test 1, one per market:** DraftKings games in November and December. Is the average size of the open-to-close move bigger in the third of games with the least returning minutes than in the third with the most? Thirds are cut
  inside each season. **Passes** only if the 95% range of the difference (whole days) is above zero in 2026 and in 2027.
- **Test 2, only if test 1 passes for spreads:** at the opener, back the team with more returning minutes in the third of games where the two teams differ most. **Passes** if it is worth more than the cut, over its whole range, in both seasons.
- **Shown only:** test 1 with the size of the spread and both teams' power ranks held fixed, since weak leagues have more turnover and looser lines.
- **Seen before:** both seasons' moves, many times; never by roster. November 2025 has few DraftKings lines, so 2026 is mostly December. A pass is a paper rule for November 2027.
- **Expected:** test 1 passes on spreads by a tenth of a point or two; test 2 fails.

**Done 2026-12-23** (`findings/2026-12-23-new-rosters.md`): dead, test 1 fails in both markets and test 2 was not run.

### Rematches: does the opener lean on the first game? (#90). Pre-registered 2026-12-23 before any run (`lab/studies/rematch_opener.py`)

The first meeting left two numbers: what the market closed at, and one noisy score. If DraftKings opens the rematch too close to the score, the line should come back.

- **Two inputs, spreads only,** added to the repeat-moves model (market number and recent moves included), both toward today's home team and from the two teams' last meeting this season:
  *old line*, that meeting's close moved to today's floor, minus today's opener; *surprise*, how far its result beat its close. Zero when there was no earlier meeting. A game on a new floor is moved by one home court a step,
  measured on home-and-home pairs of closes in 2016-2023 only.
- **Half one, now:** 2026 openers, January to March, walk-forward, cut 0, with and without the two inputs, on games that are rematches. **Goes on** only if they add expected units with a 95% range above zero, and the
  correlation with the real move is higher.
- **Half two:** 2027's rematches, once, after 2027-03-15, same bar. Only if half one passes. If it fails, the idea is dead and 2027 is never read.
- **Seen before:** 2026 openers by many studies; never by an earlier meeting. **Expected:** fails. The market number already holds the first meeting's close, and results between two teams tell little.

**Done 2026-12-23** (`findings/2026-12-23-rematches.md`): dead, half one fails, 2027 never read.

### Line moves in small games and big ones (#102). Pre-registered 2026-12-28 before any run (`lab/studies/small_games.py`)

[Krieger and Fodor (2013)](https://ideas.repec.org/a/eee/jebusi/v68y2013icp70-82.html): without a power-conference team in it, a game's line moves on information; with one, more of the move is noise. Our yardstick, beating the close,
treats every game alike.

- **Small game:** neither team is in the ACC, Big 12, Big Ten, SEC or Big East (`line_movement.POWER`). Every other game is big.
- **Measured on** every game whose DraftKings line moved from open to close, on the side it moved toward: whether that side won at the close, minus the chance the close's prices gave it. Spreads and totals apart; pushes out.
- **Test:** small games minus big games. **Explore** 2026, **holdout** 2027 to 2026-12-27, opened once and only for a market that passes explore.
- **Passes** if the difference is above zero with one-sided p < 0.05 on 2026 (whole days resampled) and above zero on 2027. That alone is a note for reading line value. It is a **bet** only if following the move at the close in small games
  also returns more than zero on 200+ bets in 2027.
- **Shown only:** both groups apart, and the return at the opener's number against what the close says it was worth.
- **Seen before:** both seasons, for all games together (`2026-12-22-clv-value.md`); never by who was playing. A true gap under about 4 points of win rate would probably be missed. **Expected:** fails.

**Done 2026-12-28** (`findings/2026-12-28-small-games.md`): dead in both markets on explore, holdout not opened.

### Openers bet on a half-posted slate (#106). Registered 2026-12-28 before any run (`lab/studies/part_slate.py`)

The rules read our number after it is scaled to the day's lines. The replay scales to the whole slate; live, only the openers up so far, and below 10 of them the last slate's scale. A check of the live code, not a search for a bet.

- **Replay** of 2026 and 2027 to 2026-12-27, evening information, at DraftKings' opener, for the six candidate opener rules. Four ways to scale:
  *whole* (the replay's); *last* (the last slate with 10+ lines, known before anything posts); *first sight* (the openers up when this one posts, itself included); *while up* (fires if any scale from first sight to the end of the slate
  would fire it, the most the live code could bet if no price moved). Live sits between the last two. Real posting order isn't saved for old games, so order is drawn at random, 5 draws.
- **Printed for each rule and for the card's two luck rules together:** bets; the share *whole* would not make (extra) and the share of *whole*'s it misses; how many of *while up*'s bets come after first sight; expected return after the cut
  (whole days resampled, 95%) of the shared, extra and missed bets, and of each way as a whole.
- **Acts if**, for the two luck rules together under *while up*, the extra bets are at least 10% of its bets and their expected return is below zero over its whole range, **and** *last* returns no more than 1 point a bet less than *whole*. Then a
  `handoff` issue asks Model to scale openers with the last slate. Otherwise the live code stays as it is. No rule or threshold changes here either way.
- **Seen before:** the whole, last and unscaled returns of every opener rule (`2026-12-22-honest-opener.md`); four live bets that came late. **Not seen:** any bet the scales disagree on.
- **Expected:** a tenth or so of bets differ, all of them right at a rule's gap, worth a little less than the rest; no action.

**Done 2026-12-28** (`findings/2026-12-28-part-slate.md`): leave it. A fifth of the bets are extra, but they return +2.3% [+1.0%, +3.6%]; the last slate's scale would do worse.

### A 40-day memory for the market number? (#108). Registered 2026-12-28, not to be read before 2027-04-15

`market_memory`'s spread half-life, 20 against 40 days, on spread games from 2026-12-29 to the season's end; everything else as frozen. **Passes if** 40 has the lower error against the next close, whole 95% range (days resampled) below
zero, and its forecast of the open-to-close move is no worse. Then a `handoff` issue for 2028; otherwise 20 stays. **Seen before:** both settings on games to 2026-12-27. The paper rules (#89) don't change either way this season.

### Fade the crowd in national TV games (#134). Pre-registered 2026-12-29 before any run (`lab/studies/tv_fade.py`)

The owner wants us betting against the public. Past bet and money percentages aren't free and cleared for us yet, so this is a **stand-in**: the games casual bettors can watch, and the sides they are known to like.

- **National TV:** ESPN's schedule lists the game on ABC, CBS, Fox, NBC, ESPN, ESPN2, FS1, TNT, TBS or truTV. Before March 15, so no NCAA tournament. Every other game is the comparison.
- **Two bets, no cuts:** the underdog at the closing spread, and the under at the closing total, in every national TV game. -110 where no price is saved.
- **Explore** 2016-2021 (totals start in 2018). **Holdout** 2022, 2023, 2026 and 2027 to 2026-12-27, opened once and only for a bet that passes explore.
- **Passes** if explore beats 52.38% with one-sided p < 0.025 against 50% (half of 0.05, for two bets), and the holdout beats 52.38% on 200+ bets and makes money. A pass is a paper rule on watch, nothing more.
- **Shown only:** games not on TV, and each season.
- **Seen before:** these closes by many studies, favorites and unders among them; never by TV. How many games each channel showed was counted before this was written, no results.
- **What a fail means:** this stand-in doesn't pay. It can't say what real bet percentages would do. **Expected:** fails.

**Done 2026-12-29** (`findings/2026-12-29-tv-fade.md`): dead in both markets on explore, holdout not opened. Real bet percentages wait for a source, #135.

### Drop the weak rules, and a record for the bets we trust most (#145). Registered 2026-12-29 before any run (`lab/studies/confidence.py`)

The owner's direction: drop weak picks, and keep a record of the higher-confidence ones.

**1. Which rules stop betting.** Read off the published replay, never off a rule's live record:
- a rule that bets the opener or the morning line stops if, over 100+ replay bets, its expected return after the cut has its whole 95% range below zero;
- a rule that bets near the close (no later line to judge it by) stops if past seasons show no profit: its history already bars it from promotion, or 100+ bets lost money overall or in the seasons after it was found.
- Dropped means `retired`: no new bets, and its past bets stay in the full record. Rules in a registered forward test have no replay by design, so they keep betting until their read date.

**2. Higher confidence.** A bet at DraftKings' opener that we expect to return **more than 2% after the cut**, at the number and price on the board. The expectation is the frozen predicted-move fit that already
runs live (`REPEAT_SPREAD`, `REPEAT_TOTAL`), so nothing is known later than the bet. 2% is the cut the predicted-move rule was registered with, not one picked now.
- **Test** on 2026 and 2027 openers, refit every day on earlier days only, each market on its own. **Passes** if the expected return's whole 95% range (days resampled) is above zero in both seasons, it beats the 0 to 2% bets by a range above
  zero, and the real return is above zero. A market that fails stays out.
- **The card's two luck rules** count as higher confidence as well, if their bets that the 2% cut misses still have an expected return whose whole range is above zero.
- **Shown only:** the bets under 2% and under zero, and how many of each.
- **Seen before:** these openers, by many studies. On spreads an older version of this prediction was printed at the same cut and cleared both seasons (`2026-12-22-predicted-move.md`); this version was seen only at a cut of 0. So a pass is a look
  back, and the site says so. The live record starts at 0-0 the day it ships and is the real test.
- **Read** the live record at 60 and 120 bets, with #78. **Expected:** both markets pass, spreads by less in 2027.

**Done 2026-12-29:** 17 rules dropped. Both markets pass: spreads +4.4% [+3.7%, +5.0%], totals +5.2% [+4.6%, +5.8%]. The luck rules' leftovers don't. Live record from 2026-12-29. `lab/findings/2026-12-29-confidence.md`
- **Amendment to #80 (agreement test), written before any read:** rules dropped here stop posting, so from 2026-12-29 their bets in that test come from the replay (`lab/studies/agreement.py` `forward_bets`). Its bar and read date don't change.

### Is the evaluator right? (#152). Registered 2026-12-29 before any run (`quant/betting/evaluator.py`, `lab/studies/evaluator.py`)

The owner's direction: an evaluator that says whether our picks are good, and a check on the evaluator.

**The evaluator.** For each rule, the card and the higher-confidence bets: how likely is it that the true return after the cut is above zero? Returns are read against the closing line (real results for rules that bet
the close). Every average is first pulled toward what an idea picked at random is worth, which is the allowance for how many ideas we tried. **Keep** at 95% or more, **drop** at 5% or less, **watch** between, and no
verdict under 30 bets (60 this season for a rule with no past seasons). Those thresholds are fixed now, as version 1.

**Setting its starting point.** The mean and spread of 2,000 random rules, from the 2025-26 season only (`fit`). Nothing from 2026-27 goes in. One run, then the numbers are committed before the tests.

**The tests, one run each.** The evaluator is used for verdicts only if 1 passes; 2 and 3 say how far to believe it, and the site shows all three.
1. **Made-up rules** whose true return we set, read every 20 bets for 400 bets, as a real one is. **Passes** if a rule that is only as good as a random one (-4.5%) is ever called keep at most 5% of the time, and one that truly
   returns +3% is ever called drop at most 5% of the time. Shown too: how often it finds the +3% rule, and how often it keeps a break-even one.
2. **Real rules nobody picked:** the same 2,000 random rules, judged on 2025-26 and followed in 2026-27. **Passes** if the keeps return more than the drops by a range (whole days resampled) above zero, and the keeps return
   more than zero. Fewer than 10 keeps or drops: no answer, said as that.
3. **Does beating the close go with profit?** The slope of real return on expected return over every opener bet. **Passes**, for each market, if its 95% range is above zero. 100% would mean every expected dollar shows up.
- If 1 fails, the thresholds get stricter until the made-up rules pass (a new version, tuned on made-up rules only), and 2 is not run again with other cuts.
- **Seen before:** these openers and closes, by many studies; the random rules never. **What this doesn't do:** promote a rule or place a bet. The promotion bar is the owner's and doesn't change.
- **Kept up:** test 1 runs with every full run, and what bets did after each verdict is followed from today, dropped rules included. An issue opens by itself when either goes wrong.
- **Expected:** 1 passes, 2 passes in college and has few keeps in the NBA, 3 passes with less than 100% showing up.
- **Added 2026-12-29 after tests 1 to 3 ran** (no random rule was ever called keep, so test 2 can't say how keeps do): **4, shown only, no pass or fail.** Our own rules, dropped ones too, judged on their 2025-26 replay alone and
  followed in their 2026-27 replay, from the published file as it stands. It flatters us, because some of these rules were found on these seasons, and it is told that way.
- **Version 2, written 2026-12-29 before it was run.** Test 1 had only made-up rules that bet the opener. On made-up rules that bet the close, version 1 **fails**: it drops a true +3% rule 100% of the time, because results
  are ten times noisier than closing lines and the starting point decides everything. The change, for every rule: a **drop** also needs the rule's own bets, all of them together, to average below zero by
  `drop_z` = 2.58 standard errors. Keep doesn't change. Test 1 now runs on both kinds of rule and both must pass; tests 2 to 4 are not run again. It was seen first that this moves verdicts on our own rules from drop to watch
  (the ones that bet the close, and the NBA's two opener totals). A watch promotes nothing.
- **Version 3, written 2026-12-29 before it was run.** Two mistakes in reading the evidence, found on the first dry run over the real book; no threshold changes. (a) A rule judged on wins and losses was given the closing line's
  precision, so one live loss outweighed 199 past bets: its error is now never under 1/sqrt(bets). (b) Rules that bet within the last hour were judged on a line move they have no time to get; like the ones that bet the close, they are now
  judged on results. Test 1 is run again on both kinds.

**Done 2026-12-29:** version 3 passes test 1 on both kinds of rule. Test 2 has no answer (no random rule was ever kept); the drops kept losing. Test 3 passes in both markets. `lab/findings/2026-12-29-evaluator.md`

### How long does an ordinary opening number last? (#165). Registered 2026-12-30 before the run (`lab/studies/number_life.py`)

A count, not a search for an edge: no bet, no result and no closing line is read. Some bets post minutes after their price was first seen. What do those minutes cost?

- **Data:** `lines.history` in the day snapshots. Every opening spread and total first seen between 3 PM and 2 AM ET, from 3 PM on 2026-12-23, when the desk began to look every 3 minutes in those hours. Games already tipped off by the
  time asked about drop out of that time only.
- **Left out:** every game with a higher-confidence bet, and how many there were. #149 reads those once, at 60 bets.
- **Counted:** the share still at the same number 5, 10, 15, 30, 60 and 120 minutes after it was first seen, spreads and totals apart and together, with whole days resampled. Also shown: the share where neither the number nor a price moved.
- **What it decides, fixed now:** 90% or more still there after 10 minutes, spreads and totals together, and nothing changes. Under 90%, a `handoff` issue asks Data to get bets that post late out faster.
- **Seen before:** the same count from looks every 10 to 15 minutes on December 21 to 23 (6% to 8% had moved within 10 minutes, 26% to 30% within an hour). Looks 3 minutes apart can only find a move up to 3 minutes late.
- **Expected:** about 90% at 10 minutes, so close to the cut.

**Done 2026-12-30:** the cut is met (96.6% at 10 minutes), so nothing changes, but ESPN refreshes these prices only about every 15 minutes and the count couldn't have failed. `lab/findings/2026-12-30-number-life.md`

### Can we see DraftKings' numbers sooner than ESPN's scoreboard shows them? (#170). Registered 2026-12-30 before the run (`lab/studies/price_lag.py`)

ESPN refreshes the prices on the scoreboard we read about every 15 minutes (`lab/findings/2026-12-30-number-life.md`). Its odds service keeps another copy of its own. Would reading both show us a new number sooner? No bet or result is read.

- **The watch:** one run on GitHub on the evening of 2026-12-30, until 11:30 PM ET, both sports, every game still to tip today and the next two days. The scoreboard once a minute; a game's odds page only when its copy says it has expired.
- **Counted:** every new spread or total number on the scoreboard, first numbers included, prices left out. How many minutes earlier the odds service had moved at least that far, 0 if it hadn't. An odds copy older than the scoreboard's last number doesn't count.
- **Passes if** the average is 3 minutes or more, on 60 or more new numbers, and the two pages agree in 99% of settled minutes (the scoreboard's number unchanged 16 minutes either side). Under 60: no answer, and one more evening is run the same way.
- **A pass** is a build for Data: the desk reads both, and the date it starts goes here, because a sooner first number changes what the forward tests see. **A fail** closes it.
- **Seen before:** a pilot of 20 games for 16 minutes the same afternoon. It found four price changes on the scoreboard and one total the odds service showed 11 minutes sooner. The bar was in the issue before that was read.
- **Expected:** just short. Two copies that each last 15 minutes and don't know about each other save 2.5 minutes on average.

**Done 2026-12-30:** dead. 2.42 minutes sooner on 152 new numbers (3 needed), and the pages agree in 96.7% of settled minutes (99% needed). `lab/findings/2026-12-30-price-lag.md`
