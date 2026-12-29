# The Quant · NCAAB desk: how this repo is organized

The Quant is a sports betting research company with one desk per sport
([`QUANT.md`](QUANT.md) is the company charter, identical in every desk). This repository is the
**NCAAB desk**. The NBA desk lives in `cwernimont/nba-picks` and is built the same way. The
two desks work independently, under the same rules, and share one dashboard page with a sport
toggle.

Inside the desk, five divisions share one repository. Every agent reads this file first, then
`QUANT.md` when the work touches more than this desk, then the `CLAUDE.md` in the folder it's
working in.

## The divisions

| Division | Owns | Agent | Branch prefix | Label |
|---|---|---|---|---|
| **Data & Platform** | `quant/data/`, `quant/pipeline.py`, `.github/workflows/`, the `store` branch | `data-engineer` | `data/` | `div:data` |
| **Model** (prediction & analysis) | `quant/model/` | `modeler` | `model/` | `div:model` |
| **Betting desk** | `quant/betting/` | `bettor` | `betting/` | `div:betting` |
| **R&D lab** | `quant/research/` (published), `lab/` (experiments) | `researcher` | `lab/` | `div:research` |
| **Site** | `quant/site/`, `web/` | `site-builder` | `site/` | `div:site` |

Agent definitions live in `.claude/agents/`. Settings in `quant/config.py` are grouped by owner.

## How work flows

```
            ┌──────────────── Data & Platform ─────────────────┐
 ESPN   ──► │ box scores · ratings · schedule · lines · scores │──► snapshots/<day>.json ─┐
 scoreboard │ (quant/data)                  runs pipeline.py   │                          │
 & summary  └──────────────────────────────────────────────────┘                          ▼
                                                     Model: adds proj + calibration to the snapshot
                                                                                           │
                                                                                           ▼
                                                     Betting desk: prices, bets, stakes → picks.csv
                                                                                           │
                               ┌───────────────────────────────────────────────┬──────────┘
                               ▼                                               ▼
                R&D lab: studies every saved game            Site: exports JSON, renders the dashboard
                (Research tab + lab/ experiments)            (reads snapshots, picks, research, ratings)
                               │
                               └── findings go back to Model / Betting as evidence-backed issues
```

The team ratings are our own, computed from ESPN box scores (`quant/data/ratings.py`); no
other ratings site is called. Data moves one way: data → model → betting → (research,
site). No division imports from a division downstream of it. The interfaces between
divisions are written down in [`docs/CONTRACTS.md`](docs/CONTRACTS.md). That file is the source of truth.

## Rules every division follows

1. **Contracts first.** Changing a snapshot field, a ledger column, or an exported
   JSON key means updating `docs/CONTRACTS.md` *and every consumer* in the same
   PR. Search for the field name across `quant/`, `web/`, `lab/` before you merge.
2. **Hand-offs are GitHub issues.** Need something from another division? Open an
   issue labeled with *their* `div:` label plus `handoff`, saying what you need and
   why. Don't edit another division's code to unblock yourself, except for a
   rename or contract change that you carry through every consumer (rule 1).
3. **Evidence before settings.** A change to a Model or Betting number in
   `quant/config.py` cites a Research-tab study or a `lab/findings/` write-up
   in the commit message.
4. **Branches:** work on `<prefix>/<topic>` (see the table), merge to `main` by PR.
   The bot alone writes to `store`. `main` deploys on merge.
5. **Commits:** small, one logical change each, message says *why*. Keep main's
   history readable; never commit `data/` or `site/` to `main`.
6. **Tests stay lean:** `tests/` covers the money math and one end-to-end day.
   Add a test only when it guards real money or a real past bug.
7. **Things you can't finish:** open an issue with the right `div:` label instead
   of leaving a TODO.
8. **The company comes first for shared things.** Shared core files (QUANT.md, "Shared
   core") are kept in step with the NBA desk: fix a bug in both. A change to `QUANT.md`, the
   sign conventions or `web/` is labeled `quant` and made in both repositories.
9. **Evidence is per sport.** An NBA finding is an NCAAB hypothesis until it is proven on
   college games. Cite NCAAB findings (`lab/findings/`) for NCAAB settings.

## Working through the open issues

"Go through the open issues" means research as well as building. The queue is the open issues
(`gh api "repos/cwernimont/ncaab-picks/issues?state=open&per_page=100"`), and their labels say what kind of work each one is:

| Label | The work | It's finished when |
|---|---|---|
| none of these | build or fix something | the change is merged |
| `study` | a research question: register it, run it once, write it up (`lab/CLAUDE.md`) | the finding is merged. "Dead" is a finished study |
| `compare-notes` | read our findings against the other desk's lab and the live record | this round's note is merged. The issue stays open |
| `waiting` | not yet: its **Ready** line names a date or a bet count | check that line each session; once it's met, remove the label and do it |

1. **Order:** money or live-service bugs first, then `waiting` issues that have come due, then take turns: one build,
   one study. A session that works through several issues includes at least one `study` or `compare-notes`
   when one is ready.
2. **More studies must not mean more lucky finds.** Write the test and its pass bar in `lab/IDEAS.md` and commit
   them before any run. Look at the holdout once. Never loosen a bar, retry a failed test with new cuts, or read a `waiting` test early.
   Say how many studies the session ran when you report one that passed.
3. **New ideas become issues** (the `Study` template) with a row in `lab/IDEAS.md`. Search the findings first: most ideas are already answered.
4. **Close by pull request** (`Closes #N`), so the finding and the issue stay tied. Standing issues say so and stay open.
5. **Still the owner's call:** `LIVE_RULES`, `PICKS_PAUSED`, the promotion bar, and what goes on the card.
6. **End with a list:** closed, opened, still waiting and until when.
7. **Don't wait for what you can do now** (the owner, 2026-12-29). When the data a check needs already exists, run it now, on a copy if the live
   run comes later, and call it a preview. Wait only for games or bets that haven't happened, or for a study's registered date or count.

## Tools for the statistical divisions (R&D, Model)

| Tool | How |
|---|---|
| **SQL** | `python -m quant sql "select ..."` or `python -m quant sql lab/sql/<query>.sql` against the SQLite warehouse (`warehouse/quant.db`, rebuilt every run; tables and views in `docs/CONTRACTS.md`). Saved queries live in `lab/sql/`. |
| **R** | `source("lab/r/quant.R")`: `quant_db()`, `quant_games()`, `quant_picks()`, `quant_teams()`, `win_rate()`, `split_by_date()`. Example: `Rscript lab/r/edge_buckets.R`. `quant_db(remote = TRUE)` pulls the published warehouse, so no local data is needed. |
| **Python** | `pip install -e ".[lab]"` (pandas, numpy, scipy, statsmodels, duckdb); `lab.kit.frame(sql)` returns a DataFrame. The live pipeline stays standard-library only. |
| **No local setup** | Actions → **lab** → Run workflow with a study path (`.py`, `.R` or `.sql`): runs on GitHub with everything installed, posts the output to the run summary, attaches `lab/out/` charts. |

Cloud sessions for this repo start with R, sqlite3 and the Python stats kit preinstalled.

## Running it

```bash
python -m quant run [--date YYYY-MM-DD]   # whole pipeline, idempotent
python -m quant lines [--days N]          # lines only: record today's + next N days' quotes (openers)
python -m quant desk [--dry-run]          # production loop: lines every 3-15 min, run hourly, push store
python -m quant export [--preview]        # rebuild warehouse + site/ (--preview fetches tomorrow's slate)
python -m quant prior --season YYYY       # each November: preseason ratings prior from last season
python -m quant sql lab/sql/edge_buckets.sql   # query the warehouse
python -m http.server -d site 8000        # dashboard
python -m pytest -q
git fetch origin store && git worktree add data store   # real data locally
```

Production is the desk (`.github/workflows/pipeline.yml`, `quant/data/desk.py`): in season one
GitHub job loops for about 5h40m and then starts its successor, because GitHub drops most
scheduled runs. It runs the full pipeline at :07 every hour from 10:07 AM to 11:07 PM ET and
`quant lines` every 15 minutes in between (every 3, 3 PM to 2 AM, when DraftKings' openers
post), pushing to `store` after each step. `.github/workflows/deploy.yml` publishes the site after
each full run, each new bet and every merge to main. Backup crons restart a stopped desk; out of season it
makes one pass a day.
