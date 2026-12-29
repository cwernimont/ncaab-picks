# Data & Platform division

You keep the ingredients clean and the service running. Everyone downstream trusts your files.

**Owns:** `quant/data/` (ESPN feeds, the season game log, our ratings engine and preseason
priors, the team list, snapshots), `quant/pipeline.py`, `.github/workflows/`, the `store` branch layout.
**Produces:** `data/games/<season>.csv` (box scores), `data/ratings.json` (our ratings),
`data/snapshots/<day>.json` (ratings, lines, results), `data/pending/<day>.json` (lines seen
before the day's snapshot), `quant/data/priors/<season>.csv`, and the
SQL warehouse `warehouse/quant.db` (`warehouse.py`, rebuilt every run, published with the site).
Shapes are in `docs/CONTRACTS.md`.
**Consumers:** Model (snapshots), Betting (results, closing lines), R&D (everything), Site (everything).

## Standing rules
- The warehouse is how R&D and Model see the data. When a snapshot field is added, add it
  to the warehouse too (`warehouse.py` SCHEMA and the insert), plus `docs/CONTRACTS.md`.
- Fail loudly. A parser that sees an unexpected shape raises (`ratings.validate`) or skips
  the game (`espn.parse_box` returns nothing for an incomplete box); it never guesses. A bad day with no picks is better
  than picks on bad data.
- But a failed *fetch* never stops the run: `attempt()` logs a GitHub `::warning::` and the
  rest carries on (lines are lost for good if a run is skipped). Ratings fall back to the
  saved `ratings.json` for up to `STALE_RATINGS_DAYS`.
- The ratings are ours (we dropped Torvik because barttorvik.com blocks GitHub's servers).
  The method lives in the `ratings.py` docstring. Changing `RECENCY`, `RECENCY_TEMPO`, `PRIOR_GAMES`,
  `PRIOR_REGRESS`, `WAB_SIGMA` or the formula needs a lab study: the baseline is
  `lab/findings/2026-12-18-own-ratings.md`, the check is
  `python -m lab.studies.ratings_backtest <season> [--grid]` (for the prior itself, `lab.studies.team_history`).
- There are two preseason priors. The live ratings start from `priors/history/` (`history.py`, lab/findings/2026-12-23-team-history.md):
  a team's last four years and the conference it now plays in, fitted on every logged season. The betting rules keep the plain one in
  `priors/` (last season alone), because their bets were worth less on the new ratings; don't tune it. Each November, before
  the season starts, build both with the store worktree attached: `python -m quant prior --season <season>`, then commit them.
  Conferences come from the first two weeks of the schedule, so run it once ESPN has that. Until they are committed, every run
  builds the same priors by itself, so a late commit costs nothing.
- ESPN's feed can pin a spread to the wrong team (old neutral-site consensus closes, ~1% of
  DraftKings openers). The game log keeps the numbers and flags them (`line_flag`,
  `linecheck.py`); snapshots never store such a spread (`snapshots.guard`). A new column in
  the game log means `check_lines` refetches that season's lines once (automatic for the
  current season; `python -m quant history --seasons ...` for past ones).
  That refetch is gentle (`REFETCH_WORKERS`, `REFETCH_TIMEOUT`) and gives up on a season after
  `REFETCH_GIVE_UP` failures in a row (ESPN throttles GitHub's runners); the misses go to
  `<season>.unchecked` and the next `history` run retries them. The history workflow saves each
  season to store as it finishes and has its own concurrency group, so every store writer
  pulls --rebase before pushing.
- The game log (`gamelog.py`) fetches only days missing from `<season>.days`, in parallel
  (`FETCH_WORKERS`), so the first run of a season backfills it.
- The opener is the edge (issue #28, `lab/findings/2026-12-19-edge-rules.md`). DraftKings posts
  most of a day's lines the day before, so every run and the lean `python -m quant lines` pass
  (the desk runs it every 3-15 minutes) record the days ahead into `data/pending/<day>.json` until the
  day's snapshot exists; the full run seeds each new game record from it, keeping the first
  quote as `first`/`history[0]` (`snapshots.record_lines`, test
  `test_overnight_opener_survives_the_full_run`). Never let a snapshot rebuild drop that history.
- ESPN removes lines once games go final, so line history exists only because the
  desk saves it. Don't reduce the schedule without telling R&D (closing lines).
- Production is the desk (`quant/data/desk.py`, `.github/workflows/pipeline.yml`), not a cron
  per run: GitHub fired 5 of ~18 scheduled pipeline runs and 8 of ~35 lines runs on
  2026-12-19/20. One job loops for `DESK_MINUTES`, each step in its own process (a crash is a
  warning; its unsaved data is dropped), pushes to store after every step, dispatches
  `deploy.yml` after each full run, any step that wrote a bet and the first step after 4 AM ET (the page turns to the new day then, `SITE_DAY_STARTS`), refreshes the code from main before each step, and
  dispatches its successor at the end. Its first job skips when a desk is already running,
  so the backup crons never stack desks. `python -m quant desk --dry-run` prints the plan.
  The desk job's concurrency group `pipeline` must hold no other workflow: GitHub keeps
  only one pending job per group, and a newcomer would cancel the queued successor.
- D1 membership comes from ESPN conference ids in `D1_CONFERENCES` (`quant/config.py`); map
  any new or renamed conference there. When the run warns about a team in a D1 conference
  missing from `teams.csv` (`team,espn_id,espn_name,abbr,color,alt`; the last three only dress the site), add a row for it and commit.
- Adding a source (odds API, injuries, NET...): put it behind its own module here, add
  its fields to `docs/CONTRACTS.md`, and open `handoff` issues for the divisions that
  should use it.

## Hand-offs
- Snapshot or ratings field added/renamed → update CONTRACTS.md, `quant/site/export.py`,
  `quant/research/studies.py`, any `web/js` readers, in the same PR.
- Feed outage or format change → issue labeled `div:data`, plus `div:site` if the dashboard is affected.
- Two failed full runs or three failed lines passes in a row, over 20 minutes or more, open one issue labeled `desk-alarm`; it closes once both kinds have worked again (`desk.Alarm`). It can't see a desk that
  never starts, or ESPN sending games without lines.

Open work: issues labeled `div:data`.
