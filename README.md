# The Quant

Daily college basketball (NCAAB) spread and total picks from our own tempo-free
efficiency ratings, built from ESPN box scores, priced against DraftKings lines. Every pick is logged,
graded, and checked against the closing line, and the results are published as a
dashboard on GitHub Pages.

It runs by itself on GitHub Actions. No app, server or AI is involved once it's set up.

## How it works

```
ESPN box scores ─► our ratings ─┐
                                ├─► project every D1 game ─► calibrate to the slate ─► shrink toward market
ESPN lines ─────────────────────┘                                                        │
                                                                                         ▼
                          dashboard ◄─ export JSON ◄─ grade + CLV ◄─ ledger ◄─ bet only if EV ≥ 3%
```

1. **Ratings**: our own opponent-adjusted offense, defense and tempo (plus four
   factors, SOS and wins above bubble for the dashboard), computed once a day from every
   D1 box score of the season (`quant/data/ratings.py`). Recent games count more, and a
   preseason prior from last season fades out over the first weeks. Checked against
   Torvik's final 2026 ratings: 0.996 correlation; out of sample they miss game margins by
   9.7 points on average (closing lines miss by ~8.5-9). See
   [`lab/findings/2026-12-18-own-ratings.md`](lab/findings/2026-12-18-own-ratings.md).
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

## How it's organized

Five divisions in one repo. Data moves one way, and every division knows its inputs,
outputs and neighbors. Start with [`CLAUDE.md`](CLAUDE.md) (the org chart) and
[`docs/CONTRACTS.md`](docs/CONTRACTS.md) (the shared data shapes).

| Division | Code | What it does |
|---|---|---|
| Data & Platform | `quant/data/`, `quant/pipeline.py`, `.github/workflows/` | fetches ESPN, keeps the season game log, computes the ratings, writes daily snapshots, runs the service |
| Model | `quant/model/` | projections, slate calibration, cover probabilities |
| Betting desk | `quant/betting/` | bet rules, staking, the ledger, grading, closing-line value |
| R&D lab | `lab/`, `quant/research/` | experiments with a holdout protocol; published studies on the Research tab |
| Site | `web/`, `quant/site/` | the dashboard and its JSON export |

Each division has a `CLAUDE.md` brief in its folder and an agent in `.claude/agents/`,
works on `<division>/<topic>` branches, and tracks its open work as GitHub issues labeled
`div:<division>`. Requests between divisions are issues labeled `handoff`.

**Analysis tools:** a SQL warehouse rebuilt every run (`python -m quant sql ...`, also downloadable
from the dashboard), an R toolkit (`lab/r/quant.R`), a Python stats kit (`pip install -e ".[lab]"`), and
a `lab` workflow that runs any SQL, R or Python study on GitHub's servers.

Bot output lives on the **`store` branch** (`picks.csv` ledger, `snapshots/<day>.json`,
`ratings.json`, `games/<season>.csv` box scores), checked out into `./data` by the workflow. Main's history stays code-only,
and `store` doubles as the audit trail.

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
python -m quant prior --season 2028 # each November: next season's ratings prior (commit the CSV)
python -m http.server -d site 8000  # view the dashboard at localhost:8000
python -m pytest -q
```

To work on real data locally, check out the store branch into `./data`:

```bash
git fetch origin store && git worktree add data store
```

## Data sources and their limits

- **ESPN** (`site.api.espn.com`), the only source: the scoreboard (games, lines,
  scores) and each game's summary (box score). Public but undocumented. Lines are
  DraftKings only, and ESPN drops them once a game is final. That's why the pipeline
  saves them as it goes. A failed fetch is a warning on the run, not a stop.
- We used to take ratings from barttorvik.com; it blocks GitHub's servers (403), so the
  ratings are now computed here.

The parsers check what they get and skip or stop instead of picking from bad data.

For entertainment. Not financial advice.

## November restart

Before opening day, use the ending year for the new season. For 2027?28 run
`python -m quant prior --season 2028` with the store worktree attached, then
`python -m lab.season_check 2028`. Review unmatched names against ESPN IDs.
New entrants may have no prior. Preserve stable keys for returning teams.
Check new conference IDs in `quant/config.py` and review the prior CSV and
team changes by PR. Run the audit again after any corrections.

Check Actions ? pipeline and enable it if inactive. Dispatch once, check
the run for missing D1 teams, fresh ratings and lines, then confirm the
next scheduled run succeeds. Leave the betting pause unchanged.
