# The Quant

College basketball (NCAAB) spread and total research, run as an automated paper-trading
desk. We build our own ratings and projections from ESPN box scores, price every D1 game
against DraftKings lines, and paper-trade a set of research rules at real prices. Every
paper pick is locked when posted, graded, and checked against the closing line, and the
results are published as a dashboard on GitHub Pages.

It runs by itself on GitHub Actions. No app, server or AI is involved once it's set up.

**Status (v1.0, December 2026): real picks are paused.** The backtests say the only edge
is at DraftKings' **opening** line, and it is gone by the close
([edge rules](lab/findings/2026-12-19-edge-rules.md)). The paper-trade ("shadow") book
measures that edge forward. A rule goes live only when it clears the promotion bar and
the owner merges a PR that lists it in `LIVE_RULES` and lifts `PICKS_PAUSED`.

## How it works

```
ESPN lines, from the evening before ─► line history (first quote = DraftKings opener)
                                                   │
ESPN box scores ─► our ratings ─► edge projection ─┼─► shadow book: ~30 rules, 1u paper picks ─► grade + CLV
                                                   │                       │
                                                   │           promotion bar met + owner PR
                                                   │                       ▼
                                                   └─────────────► real picks (LIVE_RULES; paused)
```

1. **Ratings**: our own opponent-adjusted offense, defense and tempo, plus four
   factors, SOS and wins above bubble, computed once a day from every D1 box score of
   the season (`quant/data/ratings.py`). A preseason prior fitted from each team's
   last four seasons and its conference fades out over the first weeks ([team history](lab/findings/2026-12-23-team-history.md));
   the betting rules keep the simpler prior they were tested on. They match Torvik's final 2026
   ratings at 0.996 correlation ([own ratings](lab/findings/2026-12-18-own-ratings.md)).
2. **Projection** (`quant/model/edge.py`): efficiency × opponent × pace, plus a
   regression of 3-point shooting luck, four-factor gaps and a totals model. The totals
   model covers pace interaction, 3PA/FT rates, conference scoring, neutral-site March
   games and minor postseason events. It beats the plain efficiency model walk-forward
   on margin and total error ([model edge](lab/findings/2026-12-19-model-edge.md),
   [neutral totals](lab/findings/2026-12-19-neutral-totals.md)). Each run calibrates
   one scale for margins and one for totals to the day's slate.
3. **Lines**: the desk records DraftKings quotes from the evening before
   (every 3 minutes 3 PM to 2 AM ET, every 15 otherwise). A game's first quote is the
   opener, and every quote passes a guard that rejects spreads contradicting the book's
   own moneyline ([line hygiene](lab/findings/2026-12-19-line-hygiene.md)).
4. **Shadow book** (`quant/betting/shadow.py`): about 30 research rules post flat 1u
   paper picks at the real DraftKings price, even while picks are paused. Candidates
   include the edge model's side at the opener, the model's under, DraftKings
   price-shade agreement, neutral-site dogs and 10+ point dogs; the rest are on watch.
   Each rule shows its replay, forward record, CLV and progress toward the promotion
   bar ([shadow book](lab/findings/2026-12-19-shadow-book.md)).
5. **Real picks**: rule-based. Any rule id listed in `LIVE_RULES` posts real 1u picks
   at its entry line. The list is empty and `PICKS_PAUSED = True`. The old EV/Kelly
   picker remains for the lab; at `MODEL_WEIGHT = 0.05` it rarely bets, because the
   model has no edge against the closing line.
6. **Grade**: final scores from ESPN; each pick, real or paper, is compared with the
   last pre-tip line (closing-line value).

All the numbers live in [`quant/config.py`](quant/config.py). Every Model or Betting
setting cites a findings file. The full research record is in
[`lab/findings/`](lab/findings/README.md).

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

- `.github/workflows/pipeline.yml`, the desk (`python -m quant desk`): GitHub drops most
  scheduled runs, so in season one job runs for about 5h40m and then dispatches its
  successor. Full run at :07 every hour, 10:07 AM to 11:07 PM ET: refreshes ratings,
  grades results, projects the slate, posts paper picks (and real ones, if any rule is
  live), records line moves. Lines only (about 30 seconds) every 15 minutes in between,
  every 3 from 3 PM to 2 AM ET when the next day's openers post. Every step is
  pushed to `store` as it finishes. Crons every 2 hours restart a desk that stopped; out
  of season, one pass a day. Run workflow by hand to start a desk (`desk`) or make one
  pass (`once`) when none is running.
- `.github/workflows/deploy.yml`: rebuilds the site from `store` and publishes it to
  Pages after each full run, each new bet and every merge to main.
- `.github/workflows/history.yml` (manual): backfills or re-checks past seasons, one
  season at a time, each pushed as it finishes.
- `.github/workflows/lab-data.yml` (manual): fetches the moneylines, poll ranks and player minutes the lab studies need,
  only what isn't kept yet, and saves them to `data/lab/` on the store branch.

## Run it locally

```bash
python -m quant run                 # today's betting day (Eastern time)
python -m quant run --date 2026-12-18
python -m quant lines               # record DraftKings quotes only (today + 2 days)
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

Before opening day, use the ending year for the new season. For 2027-28 run
`python -m quant prior --season 2028` with the store worktree attached, then
`python -m lab.season_check 2028`. Review unmatched names against ESPN IDs.
New Division I teams start from the average newcomer. Preserve stable keys for returning teams.
Check new conference IDs in `quant/config.py` and review the prior CSV and
team changes by PR. Run the audit again after any corrections.

Check Actions → pipeline and enable it if inactive. Dispatch once, check
the run for missing D1 teams, fresh ratings and lines, then confirm the
next scheduled run succeeds. Leave the betting pause unchanged.
