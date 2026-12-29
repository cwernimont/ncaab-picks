# Availability: who played, and the #5 "phantom edge"

**Hypothesis (#5, pre-registered in `IDEAS.md`):** our ratings come from team box scores and
don't know who is playing. When a key player is out, the market moves and the model shows a
phantom gap. The edge rules bet model-vs-opener gaps, so these games should (1) see the
open→close line move against the model and (2) lose. Dropping them should help.

**Data:** ESPN summary `boxscore.players` (minutes, starter, DNP) for every game in the 2026 and
2027 game logs: 7,676 games, all with a usable box (cached in `lab/out/players/`, 8 workers, about
6 minutes). Availability is computed from earlier games only:
- **usual minutes**: a player's mean over the team's earlier games, and his share of the team's total;
- **missing minutes**: usual share of players who sat or played under half their usual minutes;
- **key out**: a top-2 minutes player sat, with the team 3+ games in.

The `prev_` values are the team's previous game, so they are known before the open.
Lines are `strategy_replay`'s cleaned DraftKings open and close at real prices (2026 and 2027
through 2026-12-17, 6,459 games). The model is the walk-forward edge projection, as in
`shadow_replay`.

Edge-rule numbers are from main after the minor-postseason skip (a692c0e).

`python -m lab.studies.availability [fetch]`, about 2 seconds once the boxes are cached.

## Feasibility: what ESPN has

| Source | Finished games (2026–27) | Pre-tip (today/tomorrow, 126 games checked 2026-12-19) |
|---|---|---|
| `summary` `boxscore.players` | yes, every game: minutes, starter, `didNotPlay`, all listed players | **empty until tip** (checked a game 2 minutes before tip, so no lineups pre-game) |
| `summary` `injuries` block | absent (4 sampled 2026 games) | **absent in all 126** |
| `.../mens-college-basketball/injuries` (league) | — | `{"injuries": []}`; the NBA endpoint is populated |
| `teams/<id>/injuries` | — | `{}` |
| `teams/<id>/roster` | — | `injuries: []` and status `Active` for all 640 players on 40 teams |
| `sports.core.api.espn.com`, `site.web.api.espn.com` | blocked by this environment's proxy (not tested) | same |

**ESPN publishes no college injury or lineup data on the hosts we can reach.** The only
availability signal we can have before the open is who played in each team's previous game,
from the summaries the game log already fetches.

Previous-game absence is a weak proxy for this game's absence. Of the teams whose top-2
player sat, he sat again next game 35.6% of the time in 2026 (n=492) and 13.7% in 2027 (n=102).
A key player sits in about 4.5-5% of team-games, and all of those players are listed as DNP
(none were simply missing from the box).

## Result

### 1. Does the line move against the model when the model's side had a key player out last game? (yes, a little)

At the open, model side (edge projection, slate-calibrated to the openers, gap ≥ 1). Move > 0 = against the model.

| Spread, model's side… | n | mean move | against | toward |
|---|---|---|---|---|
| all | 3,442 | −0.62 ±0.05 | 19.8% | 50.0% |
| neither team had a key out | 3,093 | −0.63 ±0.05 | 19.3% | 50.2% |
| **our side's key player out last game** | 216 | **−0.31 ±0.21** | 25.9% | 41.2% |
| our side missing 25%+ minutes last game | 283 | −0.31 ±0.17 | 26.5% | 38.9% |
| opponent's key player out last game | 126 | −0.90 ±0.30 | 19.8% | 60.3% |

Totals show nothing beyond noise: over with a key out −0.75 vs −1.11, under −1.03 vs −0.90.

The direction is the one #5 predicts. The market still moves toward the model in these games,
only half as much. The phantom part is about 0.3 points of a 2.3-point mean gap.

### 2. Do the edge rules win more if we drop those games? (no: dead)

DraftKings open, real prices, walk-forward edge model (`shadow_replay`):

| Rule | all | our side key out last game | our side none out | our side missing 25%+ |
|---|---|---|---|---|
| edge-spread-open (gap 3+) | 624, 56.7%, +7.7% | **35, 60.0%, +14.0%** | 529, 58.0%, +10.1% | 40, 70.0%, +32.5% |
| edge-spread-first (modelled first look) | 575, 54.6%, +4.0% | 36, 50.0%, −4.7% | 481, 56.1%, +6.9% | 46, 65.2%, +24.0% |

| Rule | all | a key player out last game | none out |
|---|---|---|---|
| edge-total-open (gap 4+) | 874, 55.0%, +4.9% | 91, 61.5%, +17.1% (under 42, 73.8%; over 49, 51.0%) | 723, 54.1%, +3.1% |
| edge-total-first | 786, 47.4%, −9.6% | 72, 56.9%, +8.7% | 651, 45.8%, −12.6% |

Dropping the flagged games would have cost money at the open in both markets. The flagged bets
are few (35-91), so one more filter on a 600-bet rule buys nothing measurable.

**Oracle bound (ex post, not bettable).** We also split by whether the key player sat *this* game.
edge-spread-open won 59.3% (27) when our side's key player sat, against 58.1% (537) when he played.
Its CLV was +0.19 vs +1.16, so the close knew, but the result didn't. edge-total-open won 53.1% /
60.0% (over/under) when a key player sat, against 52.7% / 56.8% when nobody did. **A perfect
injury feed would not have improved the edge rules over these two seasons.**

### 3. Market only: does DraftKings price absences?

| Bet | open | close |
|---|---|---|
| Back the team whose key player sat last game | 536, **43.1%**, −17.8% | 546, 44.7%, −14.6% |
| Back the team whose key player sits this game (ex post) | 549, 45.5%, −13.1% | 564, 47.9%, −8.3% |
| Under when a key player sat last game (either team) | 550, 53.5%, +2.2% (2026 52.8%, 2027 56.5%) | 560, 52.3%, −0.1% |
| Under when nobody sat | 5,208, 50.0%, −4.5% | 5,319, 50.3%, −4.0% |

The ex-post row shows the close prices more of a real absence than the open (45.5% → 47.9%).
Injury news reaches the market after the open, as #5 assumed.

### 4. Positive outlier (post hoc, NOT pre-registered): fade the team whose key player sat last game

Found in section 3. Fade = bet the opponent, DraftKings open, real prices:

| Split | n | win | ROI | CLV |
|---|---|---|---|---|
| all | 536 | **56.9%** | **+8.8%** | +0.20 |
| 2026 Nov–Dec | 85 | 51.8% | −1.0% | +0.53 |
| 2026 Jan–Feb | 298 | 59.1% | +13.2% | +0.14 |
| 2026 Mar+ | 62 | 61.3% | +16.9% | +0.19 |
| 2027 (Nov–Dec only so far) | 91 | 51.6% | −2.0% | +0.10 |
| player back this game (ex post) | 360 | 56.7% | +8.3% | +0.16 |
| player out again (ex post) | 176 | 57.4% | +9.7% | +0.29 |
| flagged team at home / away | 277 / 259 | 59.6% / 54.1% | +13.8% / +3.4% | |
| at the close | 546 | 55.3% | +5.7% | |
| broader flag: missing 25%+ minutes | 664 | 52.1% | −0.3% | |

Against the 52.38% break-even, z ≈ 2.1 (one-sided p ≈ 0.02) before any correction for the
dozens of splits looked at in this file, so it would not survive a BH correction. The effect
doesn't care whether the player comes back, so it isn't about the absence itself. It might be
a team in turmoil (suspension, discipline, a star sitting out), or noise. It lives entirely in
January–March of one season. In November–December it is flat in both seasons (2026 51.8%,
2027 51.6%), and every 2027 game so far falls in those months. The broader missing-minutes
flag shows nothing.

**Pre-registered forward test (written now, before any 2027 January game exists):** fade the
team whose top-2 minutes player sat its previous game (definitions above, unchanged), at
DraftKings' open, games from 2027-01-01 to the end of the 2027 season. Pass if the fade wins
≥ 54% on n ≥ 150 with ROI > 0 at DraftKings' prices. ESPN keeps the boxes, so
`python -m lab.studies.availability` can grade it retrospectively in February or March without
any live field. Totals: under at the open when a key player sat last game (53.5%, both seasons
above 52.4%), same window, same bar.

## Verdict

- **#5 phantom-edge filter: dead.** The phantom move is real but small: about 0.3 points of
  the open→close move, in about 6% of games. The edge-rule bets it would drop won more, not
  less, at the open (spreads 60.0%, n=35; totals 61.5%, n=91).
- **Pre-game injury feed: none exists on ESPN for college**, and the oracle bound says a
  perfect one would not have helped the edge rules in 2026-27. Not worth another source. The
  shadow book's open→close move guard (`SHADOW_VETO_MOVE`) stays the #5 tool for close/pregame entries.
- **Live `key_out` snapshot field: not added.** The test that would justify it failed. The one
  lead (section 4) can be graded from cached boxes after the fact.
- **Keep watching:** fade the team whose key player sat last game, at the open (536, 56.9%,
  +8.8%, January–March 2026 only), and under at the open after an absence (550, 53.5%, +2.2%).
  Forward test pre-registered above. If it passes, Data adds a players log
  (`data/players/<season>.csv` from the summaries the game log already fetches) and a
  `key_out` field, and Betting gets a shadow rule.

**Hand-off:** none yet; revisit after the January 2027 forward test.

**Rerun 2026-12-28** (#112), games through 2026-12-27: January to March 2026 is identical (59.1% of 298, then 61.3% of 62), 2027's November and December are now 51.6% of 126, and nothing above changes. Who played in each game is now kept on the
store branch. Until 2027-04-15 the study leaves out games from 2027-01-01 on, so the forward test (#81) gets its one look.
