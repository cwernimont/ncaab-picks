# The Quant

Daily college basketball (NCAAB) spread and total picks from Bart Torvik's
efficiency ratings, priced against DraftKings lines. Every pick is logged,
graded, and checked against the closing line, and the results are published as a
dashboard on GitHub Pages.

It runs by itself on GitHub Actions. No app, server or AI is involved once it's set up.

## How it works

```
Torvik ratings ─┐
                ├─► project every D1 game ─► calibrate to the slate ─► shrink toward market
ESPN lines ─────┘                                                        │
                                                                         ▼
          dashboard ◄─ export JSON ◄─ grade + CLV ◄─ ledger ◄─ bet only if EV ≥ 3%
```

1. **Ratings**: Torvik's opponent-adjusted offense, defense and tempo (plus four
   factors for the dashboard), fetched once per day from his static CSVs.
2. **Projection**: possessions = tempoA × tempoB ÷ D1 average tempo; points =
   offense × opponent defense ÷ D1 average × possessions. Home court is worth ±1.4% per side.
3. **Slate calibration**: efficiency projections compress big spreads. Each
   run fits one scale for margins and one for totals so the model matches the
   market's typical size that day. Only game-specific disagreements are left to bet.
4. **Respect the market**: only 35% of a model-vs-market gap is trusted. A
   normal curve (σ 11 for spreads, 15 for totals) turns it into a probability.
5. **Bet rules**: EV ≥ 3% at the posted price; raw gap ≤ 8 pts (spreads) / 12
   (totals), since bigger gaps usually mean missing injury news; no spreads past 20;
   at most 8 plays a day; quarter-Kelly stakes, capped at 3u.
6. **Grade**: final scores from ESPN the next morning; each pick is also compared with
   the last pre-tip line (closing-line value).

All the numbers live in [`quant/config.py`](quant/config.py).

## Where things live

| Path | What |
|---|---|
| `quant/` | the pipeline (Python 3.11+, standard library only) |
| `quant/teams.csv` | Torvik name ↔ ESPN id crosswalk (rebuild: `python -m quant teams`) |
| `web/` | the dashboard: static HTML/CSS/JS, no build step, no dependencies |
| `tests/` | the betting math and one full day end to end against captured real responses |
| `data` **branch** | bot output: `picks.csv` (the ledger), `snapshots/<day>.json` (every game: ratings, projection, line history, result), `ratings.json` |

Code stays on `main`; the bot only ever commits to `data`, so main's history stays
clean and the data branch doubles as an audit trail.

## Schedule

`.github/workflows/pipeline.yml` runs hourly from 10:07 AM to 11:07 PM ET. The first
run of each day refreshes ratings, grades last night's picks, and locks
today's. Later runs record line moves (so a game's last pre-tip line becomes its
closing line) and pick up lines posted late. Every run redeploys the site.

## Run it locally

```bash
python -m quant run                 # today's betting day (Eastern time)
python -m quant run --date 2026-12-18
python -m quant export              # rebuild site/ from existing data
python -m http.server -d site 8000  # view the dashboard at localhost:8000
python -m pytest -q
```

To work on real data locally, check out the data branch into `./data`:

```bash
git fetch origin data && git worktree add data data
```

## Data sources and their limits

- **barttorvik.com**: only the static files (`<season>_team_results.csv`,
  `<season>_fffinal.csv`). The dynamic pages sit behind a browser check.
- **ESPN** (`site.api.espn.com`): public but undocumented. Lines are DraftKings
  only, and ESPN drops them once a game is final. That's why the pipeline saves
  them as it goes.

Both parsers check what they get and stop with an error instead of picking from bad data.

For entertainment. Not financial advice.
