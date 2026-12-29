# Contracts between divisions

The shapes every division relies on. Change one only together with all its
consumers, in one PR (see CLAUDE.md, rule 1).

## Sign conventions (everyone)

- `margin` = home points − away points
- `home_spread` = market line for the home team; negative = home favored
- Home covers when `margin + home_spread > 0`
- A pick's `line` is from the **bettor's** side: away +3.5, home −6.5, over/under 141.5
- Prices are American odds (`-110`, `+105`)
- The betting day is the America/New_York date

## `data/snapshots/<YYYY-MM-DD>.json` (store branch)

Written by **Data** each run, annotated by **Model**, read by Betting, R&D, Site.

```jsonc
{
  "date": "2026-12-18", "season": 2027, "created": "<UTC ISO>",
  "league": {"eff": 105.3, "tempo": 67.9},            // Data: D1 means, frozen at creation
  "params": {"hca_eff", "model_weight", "spread_sigma", "total_sigma",
             "projection"},                              // Data: model settings at creation (audit); projection = C.PROJECTION
  "calibration": {"spread_scale": 1.13, "total_scale": 1.01,
                  "n_spread": 32, "n_total": 32,         // Model: refit every run
                  "eff_spread_scale", "eff_total_scale",  // the same for proj.eff_* (from 2026-12-22)
                  "rules": {the same six}}, // fit to proj.rules (from 2026-12-23)
  "games": {
    "<espn event id>": {
      "id": "...", "tipoff": "<UTC ISO>", "neutral": false, "status": "STATUS_SCHEDULED",
      "home": "<team name>", "away": "<team name>",   // names from quant/data/teams.csv
      "event": "NIT - First Round" | null,               // Data: ESPN's notes headline (tournament, event), refreshed each run
      "ratings": {"home": Rating, "away": Rating},       // Data: frozen at first sight
      "proj": {"home_pts", "away_pts", "poss", "margin", "total",   // Model: raw, frozen once made
               "eff_margin", "eff_total",        // the plain efficiency model beside it (from 2026-12-22): the luck rules bet the difference
               "rules": {the same seven numbers},   // from 2026-12-23: the projection on the ratings the betting rules were tested on (edge.rule_ratings);
                                                 // every rule and paper bet reads it through model.rules_view; absent = `proj` itself
               "minor_post"},                    // true: NIT/CBI/CIT-type game (see below); absent before 2026-12-19
      "lines": {                                         // Data
        "book": "DraftKings",                              // one spelling, whatever the feed says (espn.book_name)
        "open":   {"home_spread", "total"},              // book's opening line
        "first":  LineState,                             // first time we saw it (maybe the day before; below)
        "latest": LineState,                             // last pre-tip value = closing line
        "history": [LineState, ...],                     // every distinct line seen, oldest first; [0] = first
        "flag": "quote_side;open_side",                  // only when a spread was rejected (below)
        "rejected": [{"home_spread", "at", "why"}]       // the rejected spreads, for audit
      },
      "result": {"home_score", "away_score"} | null      // Data, once final; `home`/`away` keep the order first seen even if ESPN swaps them (snapshots.facing)
    }
  }
}
```

`proj.minor_post` (`quant.model.edge.minor_postseason`): the game is in a minor postseason event
(NIT, CBI, CIT and the like), as far as the snapshot can tell: after Selection Sunday (the Sunday
between March 11 and 17), a campus game, or a neutral game involving a team that already played a
campus game after Selection Sunday. It finds 448 of 557 such games 2016-2026 and flags no NCAA game;
neutral-site first games (the CBI in Daytona) are missed. These games' totals run ~4.5 points over
the regular-season model (the projection includes that term), pre-2026 consensus spreads for them
are often sign-flipped, and event rules vary, so Betting should treat them as low-confidence
(lab/findings/2026-12-19-neutral-totals.md). Older snapshots lack the key: read it as false.

`Rating` = `{team, conf, record, rank, adjoe, adjde, adjt, barthag}`: our own ratings,
computed by `quant/data/ratings.py` from the season game log (below).
`LineState` = `{home_spread, home_price, away_price, total, over_price, under_price, at}`.
`event` is the first `headline` in ESPN's competition `notes`: a tournament or event name such as
"CBS Sports Classic", a conference tournament round, "NIT - First Round" or "Men's Basketball
Championship - 1st Round"; `null` for most regular-season games and in snapshots written before it
existed (read it with `.get`). It is a label for the desk and the model's postseason flags
(`proj.minor_post`), not a parsed category.

**Rejected spreads.** A spread ESPN attached to the wrong team is never stored: Data blanks
`home_spread`/`home_price`/`away_price` in that `LineState` (the total stays) or blanks
`open.home_spread`, and records it in `rejected` with `why`: `quote_side` (the quote's favourite
is the same book's moneyline underdog), `open_side` (the same for the opener), `quote_mirror`
(no moneyline; the quote mirrors an earlier quote or the opener, and our ratings' projection
backs the other side or can't tell; with nothing to compare, its favourite is the
projection's underdog by 2.5+). An earlier quote, the first observation included, can be
blanked after the fact. `flag` lists the `why`s. Consumers need do nothing: a blanked spread is
`null` like a missing one. (`quant/data/snapshots.py: guard`, issue #24.)

**Pending lines (`data/pending/<YYYY-MM-DD>.json`, store branch).** DraftKings posts most of a
day's lines the day before, long before the day's snapshot exists (it is created by the first
full run of the day, 10:07 ET). So every full run records the next `LINES_AHEAD_DAYS` (2) days'
quotes, and `python -m quant lines [--days N]` (run by the desk, `quant/data/desk.py`: every 15
minutes, every 3 from 3 PM to 2 AM ET, in season) records today's and the next N
days' quotes, then bets the openers among them (shadow book, and real picks once `LIVE_RULES` is set and unpaused; no ratings, grading, warehouse or site).
A game already in its day's snapshot is updated there (lines, `tipoff`, `status`); any other D1
game with a line goes to the day's pending file, `{date, season, games: {<id>: {id, tipoff,
neutral, status, event, home, away, lines, result}}}`, the snapshot's game shape without `ratings` or
`proj`, `lines` exactly as above and guarded the same way. When the full run creates the game's
snapshot record it starts from that `lines`, so `first` and `history[0]` are the first quote
ever seen and later quotes append. The run then drops pending games its snapshot now holds
and pending files for past days. Nothing but the pipeline reads `data/pending/`: consumers keep
reading snapshots only. Lines-only runs are idempotent (the same feed changes no file).

**Early quotes (`data/early/<YYYY-MM-DD>.json`, store branch).** DraftKings opens some big games before
a day is `LINES_AHEAD_DAYS` away. Each full run logs the quotes it finds up to `EARLY_DAYS` (7) days out, in the
pending file's shape, and never deletes them. `lines.first.at` is within about an hour of the posting time from 10 AM to 11 PM ET.
Research only: no bet, snapshot or export reads it, and `first` above is still the first quote *inside* the window.

Derived from `history` (`snapshots.pregame_line`, `snapshots.held_line`): the **pregame** line is
the one on the board `PREGAME_MINUTES` (60) before tip, what you'd see making picks an hour or
two out; the **held** line is the one that stood longest before tip. Judge the model by these,
not by last-second moves.

## `data/picks.csv` (store branch): the ledger

Owned by **Betting**. Append-only; once locked, only `result`, scores, `profit`
and `close_line` change. A bet is first graded from the day's snapshot; from the next morning every grade, score and closing line in both ledgers is held against the
game log by team name and corrected if it differs (`ledger.recheck`), so `close_line` ends as the book's close in ESPN's after-game record. Columns, in order:

`pick_id` (`<game id>-<market>`), `date`, `made_at`, `tipoff`, `game_id`, `away`, `home`,
`neutral`, `market` (spread|total), `side` (home|away|over|under), `line`, `price`, `book`,
`model_line` (calibrated fair line, bettor's side), `raw_edge` (points), `prob`, `ev`,
`units`, `result` (pending|W|L|P|void), `away_score`, `home_score`, `profit` (units),
`close_line` (bettor's side), `rule` (the shadow rule that made the pick, `""` for the EV picker
and for rows written before the column existed).

Who makes picks (`picker.make_picks`): nothing while `PICKS_PAUSED`. Otherwise, when
`config.LIVE_RULES` lists shadow rule ids, those rules make every pick (`picker.rule_picks`) and the
EV picker is idle: flat `MAX_UNITS` at the rule's entry line and price (as the shadow book would post
it, `open_only` respected), one pick per game and market (first listed rule wins; rules on opposite
sides skip the game-market), at most `MAX_PLAYS_PER_DAY` a day. For a rule pick `model_line`,
`raw_edge`, `prob` and `ev` are the model's view of that bet, not what selected it. With
`LIVE_RULES` empty the EV picker (`select`) makes picks as before.

Closing-line value: spreads `line − close_line`; overs `close_line − line`; unders `line − close_line`.

## `data/evaluator_log.csv`, `data/evaluator_control.csv` (store branch): the evaluator's memory

The log is append-only, a row when a rule's verdict is new or changes, or a new version judges it: `date, version, id, n, worth, chance, verdict`. The control file has the shadow book's columns and holds what `retired`
rules would have bet. It checks that dropping them was right and must never be shown or counted as picks.

## `data/shadow.csv` (store branch): the shadow book

Owned by **Betting** (`quant/betting/shadow.py`). Paper trades: 1 unit at DraftKings' actual
price on every rule in `shadow.RULES` (R&D's leads), posted every run even while
`PICKS_PAUSED` is set. Append-only like `picks.csv`: once posted, only `result`, scores,
`profit`, `close_line` and `close_price` change. One row per (game, rule). Columns, in order:

`shadow_id` (`<game id>-<rule id>`, plus `-<date>` when a postponed game is bet again on its new day), `rule`, `date`, `posted_at` (UTC), `entry_at` (UTC: when the entry quote was seen), `tipoff`, `game_id`, `away`,
`home`, `neutral`, `market` (spread|total), `side`, `entry` (open|first|pregame|close), `line` (bettor's
side), `price`, `book`, `open_line` (the book's opener, bettor's side), `move` (points the line moved
against `side` from the open to entry; + = against us), `vetoed` (True when `move` ≥
`SHADOW_VETO_MOVE`, the #5 guard; still posted so the guard can be measured), `units` (1.0),
`result` (pending|W|L|P|void), `away_score`, `home_score`, `profit` (units), `close_line`,
`close_price`, `model_edge` (points the calibrated projection sat toward `side` from `line` when the bet was posted; blank before 2026-12-23; recorded for `lab.studies.agreement forward`, read by no rule), `predicted` (the return after the cut we expected when it was posted, 0.031 = +3.1%, for rules that predict the line move; blank for the rest and before 2026-12-29). A bet is higher confidence (`Paper.confident`) when its rule is in `CONFIDENT_RULES`, `predicted` is above `CONFIDENT_CUT` and it isn't late. CLV is computed as for picks (spreads and unders `line − close_line`, overs
`close_line − line`).

No rule fires on a minor postseason game (NIT/CBI/CIT: the snapshot's `proj.minor_post`).

Entry points. `open` posts at the first quote we ever saw (`lines.first`), in the pass that sees it:
usually `quant lines` the evening before (`pipeline.post_openers`), with the ratings already saved in
`ratings.json`, tonight's games counted as rest but not as results. It posts only while that quote
stands: seen in the last `OPEN_POST_MINUTES` (45), number and both prices unmoved. An `open_only` rule also needs it
to be the book's opener (`lines.open`) for its market. `first` posts in the run that creates the day's
snapshot (10:07 ET) at the line then on the board. `pregame` and `close` post within `PREGAME_MINUTES`
of tip at the latest line. Nothing posts after tip. Each rule sees only team context built from games
before game day. A game that leaves the schedule voids its bets after `VOID_AFTER_DAYS`.

**Late rows.** Until 2026-12-22 the 10:07 run wrote `open` and `first` bets at a quote from the night
before, which was usually gone (lab/findings/2026-12-22-honest-opener.md). A row whose `posted_at` is more
than `OPEN_POST_MINUTES` after its `entry_at` is *late*: it stays in the ledger and on the site
(`late: true`, `live_late`), and is left out of `live`, the promotion bar and readiness.

`quant/betting/shadow_replay.json` (main, committed; `python -m lab.studies.shadow_replay --publish`):
`{made, made_by, note, projection, rules: {<rule id>: Replay}}`, where `Replay` = `Stats` plus `seasons`,
`per_week` (bets per week, each season's first to last bet), `per_week_by_month: {<month 1-12>: bets
per week in that calendar month}` (absent in files made before 2026-12-19),
`by_season: {<season>: Stats}` (what the history check reads: `shadow.history`), `holdout: {seasons, ...Stats} | null` (the replay seasons after
the ones the rule was found on), `veto: {move, kept: Stats, vetoed: Stats}`, and, for rules that
use the model, `base: Replay` (the same rule on the efficiency model; the main numbers use
`projection`, fit walk-forward on earlier seasons only). Replay entries: `open` = DraftKings'
open, `first` = a modelled first look half-way from the open to the close, `pregame`/`close` = the close.
`Stats` = `{n, w, l, p, units, roi, win, clv_n, clv_mean, clv_lo, clv_hi, beat, tied, behind, worth, worth_lo, worth_hi}` (`beat`, `tied`, `behind`: bets whose number was better than, the same as or worse than the close; absent from the saved replay file. ROI per unit risked at the
book's prices; intervals are 95%; `worth` = expected profit per unit if the close was fair, `markets.value_at_close`, null in replays of rules that bet the close; `C.WORTH_FAIR` lists the markets where it can be taken at face value).

## Phone alerts (`quant/betting/alerts.py`, `.github/workflows/alerts.yml`)

After a step is saved to `store`, the desk runs `quant alerts --since <step start, UTC>`. If a rule the site calls `candidate` (or `live`) posted an
`open` bet since then, it starts the `alerts` workflow with the input `message`, a JSON string:
`{title, body, url, tag, at, stood}`, and the input `at`. `at` is when the desk first saw the price and `stood` when it last found it unmoved, in the step
that made the bet (UTC): the phone adds "Price seen 40 seconds ago" to the body, and past 10 minutes "still there 20 seconds ago" too, and `quant alerts --speed` reads it back from the runs' titles, split into the wait until the desk sent it (long when the bet came after its price) and the sending itself. The body starts with the worst price still worth taking (`shadow.Rule.slip`), and the strongest rule comes first
(replay `worth`). `url` is a page of the site as a hash (`#matchup?game=…&sport=…` for one bet, `#paper?sport=…` for several). Late bets and
games under way are left out, and two rules on one side of a game are one bet. The message is public, like everything in this repository.

`PHONE_ALERTS` (repository secret, read only by that workflow): one code per phone, separated by spaces or new lines. A code is unpadded base64url of
`{endpoint, p256dh, auth, key}`: the phone's push subscription and the private half (32 raw bytes, base64url) of the key pair the subscription was
made with. `web/js/alerts.js` makes it on the phone; `web/sw.js` shows the message. Never print a code or an endpoint.

## `data/ratings.json` (store branch)

Owned by **Data**. `{date, season, teams: {<team name>: Profile}}`, where a Profile is the
`Rating` fields plus `games` (D1 games rated), `sos, ncsos, wab, conf_record` and the four factors/shooting:
`efg_o efg_d to_o to_d orb_o orb_d ftr_o ftr_d tp_o tp_d twp_o twp_d ft_o ft_d tpr_o tpr_d ast_o ast_d`
(percentages, e.g. 55.5). `orb_d` = opponents' offensive rebound rate (lower is better).

## `data/games/<season>.csv` (store branch): the season game log

Owned by **Data** (`quant/data/gamelog.py`); the input to our ratings. One row per finished
D1-vs-D1 game, from ESPN box scores (`summary?event=<id>`). Seasons are named by the year they
end. Columns, in order:

`date`, `game_id` (ESPN event id), `neutral`, `conf_game`, `periods` (2 = regulation, 3 = one OT),
`home`, `away`, `home_conf`, `away_conf` (ESPN conference ids), `h_pts`, `a_pts`, then for each side
(`h_`, `a_`): `fgm fga tpm tpa ftm fta orb drb to ast`, then the book's numbers as ESPN keeps
them after the game (`pickcenter`, DraftKings): `book`, `open_spread`, `open_home_price`,
`open_away_price`, `close_spread`, `close_home_price`, `close_away_price` (spreads from the home
side), `open_total`, `open_over_price`, `open_under_price`, `close_total`, `close_over_price`,
`close_under_price`. Blank when ESPN has no line (much of November 2025). Then the box-score
extras for each side (`h_`, `a_`: `stl blk pf tech fbp paint pts_off_to lead`, blank when ESPN
lacks them) and `line_flag`.

`line_flag` (`quant/data/linecheck.py`): `""` when the logged lines passed every check, else
`;`-joined codes. The numbers are kept as ESPN sent them, except that a non-DraftKings close
flagged `close_side` is stored re-signed onto the team the moneyline (or the other providers)
favour, prices swapped; ESPN's number was `-close_spread`. Filter on the flag.

| Code | Meaning | Drop it from |
|---|---|---|
| `close_side` | closing spread favours the same book's moneyline underdog (or, with no moneyline, the team most other providers make the underdog): ESPN's pre-2026 consensus at neutral sites | anything using the close |
| `close_model` | a non-DraftKings neutral-site closing spread 10+ points from our pre-game ratings projection (both teams rated) | anything using the close |
| `open_side` | opening spread contradicts the opening moneyline | anything using the open |
| `open_flip` | open spread moved 7+ to the close, or mirrors it (sign flipped, 3+ points) | anything using the open |
| `open_total` | opening total 8+ points from the close | anything using the open total |

A season logged before the checks existed reads `line_flag` as missing (`None`; NULL in SQL)
until `python -m quant history --seasons <season>` (or the next run, for the current season)
rewrites the file and checks it, refetching each game's lines from ESPN.

`data/games/<season>.days` lists the dates already collected in full; each run fetches only
the missing ones.
`data/games/<season>.unchecked` (only while non-empty) lists games whose lines ESPN wouldn't serve
for the feed checks: their `line_flag` holds the number checks only. `python -m quant history`
retries them.

## `data/lab/<name>.json.gz` (store branch): games fetched for studies

Written by the `lab-data` workflow only (run by hand; `python -m lab.fetched`, `lab/fetched.py`), read by the **R&D** lab only. One JSON object each, 2016 on.
`parlay_lines`, by ESPN game id: `{book: [home open, away open, home close, away close]}`, American moneylines, null where blank. `ranks`, by day then game id: `{home, away}` AP rank as ESPN's scoreboard
showed it, 99 = unranked. `players_2026`, `players_2027`, by game id: `{home, away}`, each a list of `[athlete id, name, starter, minutes]`, 0 minutes = did not play; one file a season, so a finished season is saved once. An empty answer from ESPN is left out and asked for again next time. A study run on its own fetches only what's newer than the copy and keeps that in `lab/out/`.

## `quant/data/priors/<season>.csv` and `quant/data/priors/history/<season>.csv` (main)

Owned by **Data**. Two preseason starting points for `<season>`, both written by `python -m quant prior --season <season>` and
built on the spot while a file is missing. Columns: `team, conf, adjoe, adjde, adjt`.
- `history/` (`quant/data/history.py`, worth `HISTORY_PRIOR_GAMES` games): what the live ratings start from. Fitted from each team's last four
  data-only final ratings and last season's ratings of the conference it now plays in, on earlier seasons only; `conf` is the
  conference of `<season>` itself. 2027 onward.
- the plain one (worth `PRIOR_GAMES` games): last season's final ratings, computed without that season's own prior (a data-only
  final), pulled toward average. The betting rules' ratings (`edge.rule_ratings`), the line checks and lab replays start from it.

## `quant/research/outliers.json` (main): the published outlier board

Owned by **R&D**; regenerated with `python -m lab.studies.outlier_board --publish` from
`lab/out/outliers.json` (`python -m lab.scan --board ...`, gitignored) plus the hand-entered
rules that held in the situations and strategy studies. Committed, because CI never runs the lab.

```jsonc
{
  "updated": "2026-12-18", "break_even": 0.5238, "made_by": "python -m lab.studies.outlier_board --publish",
  "noise": [{"target": "cover|cover_open|over|over_open", "market": "spread|total", "line": "open|close",
             "outliers": 91, "holds": 6, "expected": 12.6,   // HOLDS a no-skill rule would get, summed
             "placebos_held": 0}],
  "rows": [{
    "id": "scan-over-c-conf-pair-metro-under",              // stable slug
    "rule": "MAAC conference game → bet under",             // plain words
    "code": "c_conf_pair = Metro -> bet under" | null,      // scanner rule; null when hand-entered
    "family": "scan|situation|strategy",
    "market": "spread|total", "line": "open|close",
    "split": "2015-23 → 2026-27",                           // explore → holdout seasons
    "explore": {"win": 0.532, "n": 666}, "holdout": {"win": 0.638, "n": 152},
    "roi": 0.219 | null,                                    // holdout, per unit, at the book's prices
    "q": 1.0 | null,                                        // Benjamini-Hochberg over every rule tried
    "label": "HOLDS|BASE|FADES|THIN",                       // definitions in lab/scan.py label()
    "both_splits": true,                                    // also held on the 2015-20 → 2021-23 era split
    "era": {"what", "explore", "holdout", "n", "label", "same_side"} | null,
    "era_note": "No openers before 2026" | null,            // why there is no era check
    "source": "lab/findings/<file>.md", "note": "..." | null
  }]
}
```

## Site JSON (`site/data/*.json`, built by `quant/site/export.py`)

| File | Shape | Consumers |
|---|---|---|
| `meta.json` | `{sport, sports, generated, today, picks_paused, params, display_names, looks, preview}`; `sport` = `{id, label, name}` of this desk (`"ncaab"`), `sports` = `quant/config.py` `SPORTS` (every desk: `{id, label, name, repo, url}`), which the page's sport toggle uses (`web/js/sports.js`; QUANT.md); `params` = `{hca_eff, model_weight, spread_sigma, total_sigma, min_ev, kelly_fraction, max_units, max_plays_per_day, max_raw_edge: {spread, total}}` from `quant/config.py` | every tab (Rubric: the betting rules; Paper trades: sizing on the go-live checklist) |
| `meta.json` details | `today` is the day the page shows: it turns over at `SITE_DAY_STARTS` (4 AM ET, `pipeline.site_today`), not midnight. `display_names` maps internal team keys to ESPN labels for browser rendering only. `looks` maps each team key to `[abbr, color, alt]` from `quant/data/teams.csv` (ESPN's abbreviation and hex colors without `#`, either color may be empty), for the team crests. `preview` lists tomorrow's scheduled D1 games as `{id,date,tipoff,home,away,neutral,first:{home_spread,home_price,away_price,total,over_price,under_price}\|null}` (`first` null until the book posts a spread or total), empty on fetch failure or offline export (`quant export` without `--preview`; the deploy workflow passes it). Excluded from snapshots and grading. | Matchup (game picker, market line) |
| `games_table.json` | list of games as a table, `{cols, rows}` with key names once (`export.as_table`, read by `untable` in `web/js/util.js`; a nested object is a column `[name, cols]`). About 390 bytes a game, so a full NCAAB season is near 2.5 MB. Before the day's first full run, today's games are a `first_look: true` row each (absent otherwise): the pending lines projected with the saved ratings (`export.first_look`), never saved as a snapshot. Each game: snapshot game fields flattened + `date`, `season`, `hr`/`ar` (ratings incl. record/conf), `first`, `close`, `model: {home_line, total}` (calibrated), `proj_source` (`"edge"` \| `"efficiency"` \| `"unknown"`: which model froze `proj`; the snapshot's `params.projection` when present, else inferred by re-running the efficiency model on the snapshot's ratings and `params.hca_eff`) | Today, Games, Pick history drill-downs, Matchup (frozen projection + its label) |
| `model.json` | the live projection's inputs, for projecting any two teams in the browser: `{sport: "ncaab", projection, asof, season_start, hca_eff, prior_games, old: {league: {eff, tempo}, prior_games, teams: {<team>: {adjoe, adjde, adjt}}} (this morning's `edge.rule_ratings`, for the paper-rule panel), early_days, coef: edge.PARAMS (luck, pace, margin, total, conf), league: {efg, tov, orb, ftr, tpar, tp, ft}, teams: {team: {g, o: {factor: rate}, d: {factor: rate}, tpa_o_pp, tpa_d_pp}}}`. `teams`/`league` are `quant.model.edge.team_factors(game log, asof)` (games before `asof` = export day), rates rounded to 5 decimals. `teams` is `{}` (and `coef` null) when `PROJECTION` isn't `"edge"` or there's no game log; the tab then shows the efficiency model. `web/js/stats.js` `edgeProject()` must match `edge.project` to 0.01 points. | Matchup |
| `moves.json` | `{game id: [[minutes since 1970, home spread, total], ...]}` (`export.moves_doc`): every DraftKings number we saved before tip-off, a row where the spread or total changed, prices left out; waiting games included | Matchup, "How the line moved" (fetched when a game is opened, `D.moves()`) |
| `picks.json` | ledger rows + `selection`, `clv` | Today, Performance, Pick history (`rule` labels a rule pick and links to it on the Scoreboard; its `ev` and `raw_edge` show as "model view") |
| `teams.json` | copy of `ratings.json` | Matchup, Teams, Rubric |
| `research.json` | `quant.research.report()` output | Research |
| `shadow.json` (`evaluator`) | `data/evaluator.json`, written by `evaluator.update` in every full run (`evaluator.current` works it out on a page built before the first; null if it fails): `{date, version, keep, drop, verdicts, check, outcomes, tests, slipping, since}`. `verdicts` is keyed by rule id plus `card` and `confident`: `{verdict: keep/watch/drop/early, chance, likely, n, live_n}` (`chance` that the true return after the cut is above zero, `likely` that return). `check.open` and `check.close`: mistakes on made-up rules (`fooled, even, missed, found, needs, ok`). `outcomes`: `{n, worth, lo, hi}` of the bets made after each verdict. `slipping`: reasons not to trust the verdicts, empty when fine | Scoreboard (Are the picks good?), `desk.evaluator_issue` |
| `shadow.json` | `quant.betting.shadow.report()` plus `replay_projection` (export adds the replay file's `projection`, the model behind the main replay numbers of model rules; their `replay.base` is the efficiency model; null when there's no replay file): `{updated, veto_move, promote, promote_short, history_seasons, replay_made, replay_projection, sharp: {min (SHARP_MIN), all, spread, total: `Stats` over every bet once, without late bets and rules that bet the close}, confidence: {cut, rules, since, min, all, spread, total: `Stats` over the higher-confidence bets, past: {made, seasons, all, spread, total: {n, w, l, roi, worth, worth_lo, worth_hi}} \| null (what the definition did in past seasons, `quant/betting/confidence_past.json`; null = nothing shown to work yet)}, rules: [{id, name, exact (the precise test when `name` is in plain words, else empty), market, entry, source, explore, evidence (replay\|walk-forward\|forward-only: forward-only = no replay number that isn't its own fit or selection season), open_only, status (watch\|candidate\|live\|retired: posts nothing new), bar: {clv (closing-line value and its `worth` both clear zero), roi, ready, sharp (sharp\|leaning\|short\|against\|few\|na: `shadow.sharpness`, the rule against the closing line; short or against keeps a watch rule from becoming a candidate on roi), history (held\|failed\|short: SHADOW_HISTORY_SEASONS+ replay seasons and profitable over all of them and over `replay.holdout` when it has bets, or not, or fewer seasons; failed is never ready), clv_n, roi_n (the forward bets this rule needs), units_min (the profit a rule that bets the close needs at its current count; null for the rest)}, live: Stats (late rows left out), live_late: Stats (only them), live_kept: Stats (vetoed picks left out), replay: Replay \| null}], readiness: Readiness, card: {rules: [rule id], per_day} (`CARD_RULES` and `MAX_PLAYS_PER_DAY`; no rules = this desk has no card yet), worth_fair: [market], pick_table: {cols, rows} (the picks below, column names once; `web/js/app.js` turns it back into `picks`), picks: [{date, game_id, matchup, rule, market, card (bool: one of the few bets a bankroll would follow, `shadow.card`), side, entry, line, price, posted_at, entry_at, late, tipoff, open_line, move, vetoed, close_line, close_price, model_edge, predicted, confident, clv, worth, result, profit}], expected: [{date, game_id, rule, market, side, entry, line, price}]}` (`expected`: today's bets still to come, what each pregame or close rule would bet if the current line held (`shadow.expected`); display only, never in the ledger. `picks` newest first; shapes in the shadow book section above). `Readiness` (`shadow.readiness`, the go-live view; absent from the empty fallback) = `{asof, picks_paused, live_rules, season_end, opener: {days, spread: {n, at_open}, total: {n, at_open}} (share of the last 7 slates' first looks still at DraftKings' opener), rules: [{id, market, entry, status, listed (in LIVE_RULES), posted, pending, first_posted, per_week (expected bets this week), rate_from (forward\|replay), n, units, roi, win, clv_n, clv_mean, clv_lo, clv_hi, worth, worth_lo, worth_hi, bar, need: {clv, roi} (bets still short of SHADOW_PROMOTE), eta: {clv, roi, ready} (date the bet counts are reached at that pace; null if not within 400 days), after_season}]}`, one row per candidate or live rule. Export writes `{updated: null, rules: [], pick_table: {cols: [], rows: []}}` when the module is missing or `report()` fails (a run-page warning). | Bets (the card, results) and Scoreboard (`sharp`, `bar.sharp`, `worth`; readiness: the "Road to live picks" panel; rules: status, entry, evidence, open_only, live, live_kept, live_late, replay + holdout + base, bar; picks, `late` ones listed but never totalled), Today (what the paper trader would bet: the card's `picks`, or candidate and live rules' `picks` and `expected` where the desk has no card, highlighted on tickets, game cards and the gap board; watch rules as a quiet note; the last slate's record, first readiness ETA) |
| `outliers.json` | copy of `quant/research/outliers.json` (above); `{updated: null, noise: [], rows: []}` when missing or unreadable | Research (Positive outliers board) |

Live scores are not part of this contract. While games are on, the page reads ESPN's public
scoreboard in the visitor's browser (`web/js/score.js`) for display only; `games_table.json` results
stay the only source for grading and records, and the page works without the feed.

## SQL warehouse (`warehouse/quant.db`, published as `site/data/quant.db`)

Built by **Data** (`quant/data/warehouse.py`) from the store branch on every run; never
committed. Read by R&D, Model, and anyone with R, Python, DuckDB or a SQL client.

| Object | Grain | Notes |
|---|---|---|
| `games` | one row per (date, game_id) | snapshot flattened: `home_/away_` rank, adjoe, adjde, adjt, barthag; `proj_*` (raw; `proj_minor_post` 1/0, NULL before it existed); `model_home_line`, `model_total` (calibrated); `open_*`, `first_*`, `pregame_*`, `held_*`, `close_*` lines and prices; scores; `line_flag` (snapshot `lines.flag`, NULL when nothing was rejected); `event` (snapshot `event`) |
| `calibration` | one row per date | `spread_scale`, `total_scale`, `n_spread`, `n_total` |
| `team_ratings_daily` | (date, team) | morning ratings of every team that played: a season-long trend |
| `teams` | one row per team | latest full profile (four factors, shooting, SOS, WAB), `as_of` date |
| `picks` | one row per pick | the ledger plus `selection`, `clv` |
| `v_games` | view on `games` | adds `actual_margin/total`, `spread_edge_home`, `total_edge_over`, `home_vs_close`, `total_vs_close`, `home_vs_pregame`, `total_vs_pregame`, `spread_move`, `total_move`, `spread/total_model_side_won` (1/0, NULL on push or no line), `line_ok` (0 when a spread quote was rejected live or the game log flags the close `close_*`; NULL with no spread) |
| `v_picks` | view on `picks` | adds `won` (1/0) |
| `box_scores` | one row per game, every season | the game log above (`line_flag` included), plus `season` |
| `v_box_scores` | view on `box_scores` | adds `close_ok`, `open_ok` (spread), `open_total_ok`: 1 usable, 0 flagged (for `close_ok` also a `book` that is another site's model, `numberfire` or `teamrankings`), NULL when there's no such line or the season isn't checked yet |
| `v_team_games` | (game, team) | each team's side of every game: `pts`, `opp_pts`, `poss`, `off_eff`, `def_eff`, `efg`, `venue`, `won` |

Adding a column is a contract change: update this table and `lab/r/quant.R` helpers if they rely on it.

## Python interfaces

| Division | Public interface |
|---|---|
| Data | `espn.fetch_scoreboard`, `espn.fetch_game`, `gamelog.update/load/check_lines`, `linecheck.flags`, `ratings.compute/load_prior/make_prior/ratings_from_profiles`, `teams.load`, `snapshots.load/save/update/pregame_line/held_line/record_lines/load_pending/prune_pending`, `warehouse.build/query` |
| Model | `quant.model`: `project`, `annotate(snap, fallback=None)` (`fallback`: last slate's scales, for an evening's first openers), `first_look(pend, profiles)` (a day before its first full run, never saved), `calibrated(rec, cal)`, `cover_prob(raw_edge, market)`; `quant.model.edge.team_factors(rows, asof)` (morning team factors the live projection uses), `edge.minor_postseason(...)` / `edge.minor_post_teams(...)` (the `proj.minor_post` flag); `quant.model.memory.market_memory(day, market)` (what past lines alone say: the market number and the teams' recent opener moves; read by the shadow rules with `market_memory`) |
| Betting | `markets.spread_options/total_options/is_bet/grade/payout`, `picker.make_picks/rule_picks/settle`, `ledger.load/save/summarize`, `shadow.update/load/card/report/fires/expected/readiness` |
| R&D | `quant.research.load_rows()`, `quant.research.report()` |
| Site | `quant.site.export.write(ledger, today, preview=None)` |

### Rubric weight export

Use **Rubric → Export weights** and save the file as `rubric.json` in the repository root.
Run `python -m lab.studies.rubric rubric.json --season 2027` with the store data checked out.
The download contains version 1 and a cats array. Each entry holds a category
weight and a factors object keyed by the stat names in web/js/stats.js.
Weights are integers from 0 to 100. Missing factors are excluded before
normalization. No team scores, picks or personal data are sent anywhere.
