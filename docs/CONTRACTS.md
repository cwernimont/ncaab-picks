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
  "params": {...},                                       // Data: model settings at creation (audit)
  "calibration": {"spread_scale": 1.13, "total_scale": 1.01,
                  "n_spread": 32, "n_total": 32},        // Model: refit every run
  "games": {
    "<espn event id>": {
      "id": "...", "tipoff": "<UTC ISO>", "neutral": false, "status": "STATUS_SCHEDULED",
      "home": "<Torvik name>", "away": "<Torvik name>",
      "ratings": {"home": Rating, "away": Rating},       // Data: frozen at first sight
      "proj": {"home_pts", "away_pts", "poss", "margin", "total"},  // Model: raw, frozen once made
      "lines": {                                         // Data
        "book": "DraftKings",
        "open":   {"home_spread", "total"},              // book's opening line
        "first":  LineState,                             // first time we saw it
        "latest": LineState                              // last pre-tip value = closing line
      },
      "result": {"home_score", "away_score"} | null      // Data, once final
    }
  }
}
```

`Rating` = `{team, conf, record, rank, adjoe, adjde, adjt, barthag}`.
`LineState` = `{home_spread, home_price, away_price, total, over_price, under_price, at}`.

## `data/picks.csv` (store branch): the ledger

Owned by **Betting**. Append-only; once locked, only `result`, scores, `profit`
and `close_line` change. Columns, in order:

`pick_id` (`<game id>-<market>`), `date`, `made_at`, `tipoff`, `game_id`, `away`, `home`,
`neutral`, `market` (spread|total), `side` (home|away|over|under), `line`, `price`, `book`,
`model_line` (calibrated fair line, bettor's side), `raw_edge` (points), `prob`, `ev`,
`units`, `result` (pending|W|L|P|void), `away_score`, `home_score`, `profit` (units),
`close_line` (bettor's side).

Closing-line value: spreads `line − close_line`; overs `close_line − line`; unders `line − close_line`.

## `data/ratings.json` (store branch)

Owned by **Data**. `{date, season, teams: {<Torvik name>: Profile}}`, where a Profile is the
`Rating` fields plus `sos, ncsos, wab, conf_record` and the four factors/shooting:
`efg_o efg_d to_o to_d orb_o orb_d ftr_o ftr_d tp_o tp_d twp_o twp_d ft_o ft_d tpr_o tpr_d ast_o ast_d`
(percentages, e.g. 55.5). `orb_d` = opponents' offensive rebound rate (lower is better).

## Site JSON (`site/data/*.json`, built by `quant/site/export.py`)

| File | Shape | Consumers |
|---|---|---|
| `meta.json` | `{generated, today, params}` | every tab |
| `games.json` | list of games: snapshot game fields flattened + `date`, `season`, `hr`/`ar` (ratings incl. record/conf), `first`, `close`, `model: {home_line, total}` (calibrated) | Today, Games, Pick history drill-downs |
| `picks.json` | ledger rows + `selection`, `clv` | Today, Performance, Pick history |
| `teams.json` | copy of `ratings.json` | Matchup, Rubric |
| `research.json` | `quant.research.report()` output | Research |

## SQL warehouse (`warehouse/quant.db`, published as `site/data/quant.db`)

Built by **Data** (`quant/data/warehouse.py`) from the store branch on every run; never
committed. Read by R&D, Model, and anyone with R, Python, DuckDB or a SQL client.

| Object | Grain | Notes |
|---|---|---|
| `games` | one row per (date, game_id) | snapshot flattened: `home_/away_` rank, adjoe, adjde, adjt, barthag; `proj_*` (raw); `model_home_line`, `model_total` (calibrated); `open_*`, `first_*`, `close_*` lines and prices; scores |
| `calibration` | one row per date | `spread_scale`, `total_scale`, `n_spread`, `n_total` |
| `team_ratings_daily` | (date, team) | morning ratings of every team that played: a season-long trend |
| `teams` | one row per team | latest full profile (four factors, shooting, SOS, WAB), `as_of` date |
| `picks` | one row per pick | the ledger plus `selection`, `clv` |
| `v_games` | view on `games` | adds `actual_margin/total`, `spread_edge_home`, `total_edge_over`, `home_vs_close`, `total_vs_close`, `spread_move`, `total_move`, `spread/total_model_side_won` (1/0, NULL on push or no line) |
| `v_picks` | view on `picks` | adds `won` (1/0) |

Adding a column is a contract change: update this table and `lab/r/quant.R` helpers if they rely on it.

## Python interfaces

| Division | Public interface |
|---|---|
| Data | `torvik.fetch_profiles`, `torvik.ratings_from_profiles`, `espn.fetch_scoreboard`, `teams.load`, `snapshots.load/save/update`, `warehouse.build/query` |
| Model | `quant.model`: `project`, `annotate(snap)`, `calibrated(rec, cal)`, `cover_prob(raw_edge, market)` |
| Betting | `markets.spread_options/total_options/is_bet/grade/payout`, `picker.make_picks/settle`, `ledger.load/save/summarize` |
| R&D | `quant.research.load_rows()`, `quant.research.report()` |
| Site | `quant.site.export.write(ledger, today)` |
