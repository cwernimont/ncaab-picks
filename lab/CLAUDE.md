# R&D lab

The research division's workspace: try odd stat pairings, hunt for biases the market
misses, and prove or kill ideas with data. Nothing here touches live picks directly.

**Owns:** `lab/` (experiments) and `quant/research/` (studies that graduated to the dashboard).
**Consumes:** the full dataset: every D1 game in `data/snapshots/` (ratings, raw and calibrated
model lines, open/first/closing lines, results), the ledger, and `data/ratings.json`.
Get it locally with `git fetch origin store && git worktree add data store`.
**Feeds:** Model and Betting through evidence-backed `handoff` issues; Site through the Research tab.

## The protocol (why most "edges" are noise)

1. **Write the hypothesis first.** Every open idea is a `study` issue: that's the queue. Before you run one,
   register it in `IDEAS.md` (what you expect, why the market might miss it, the settings and the pass bar) and
   commit that. The commit is the proof that the test came before the result.
2. **Study it** in Python (`lab/studies/`), R (`lab/r/`) or SQL (`lab/sql/`). Every study splits games
   by date: build and tune on the **explore** set (earlier ~70%), then look at the
   **holdout** (latest ~30%) once.
3. **Bar for "real":** the effect survives in the holdout, has 200+ holdout games (or a
   clear note on why fewer are enough), and has a reason to exist. Check closing-line value
   too: a real edge usually shows up as the line moving our way.
4. **Write it up** in `lab/findings/<YYYY-MM-DD>-<name>.md` (template in `findings/README.md`),
   win or lose. Dead ends are findings too and stop the next agent from repeating them.
5. **Promote:** a survivor becomes (a) a study in `quant/research/studies.py` so the
   dashboard tracks it daily, and/or (b) a `handoff` issue to `div:model` or `div:betting`
   with the finding linked. They decide whether to change settings.

## Your tools

Use whichever fits the question; they all read the same warehouse (`docs/CONTRACTS.md`).

```bash
python -m quant warehouse                         # (re)build warehouse/quant.db from ./data
python -m quant sql lab/sql/edge_buckets.sql      # SQL: saved queries live in lab/sql/
Rscript lab/r/edge_buckets.R                      # R: source("lab/r/quant.R") for helpers
python -m lab.studies.tempo_mismatch_totals       # Python: lab/kit.py (stdlib) or kit.frame(sql) → pandas
pip install -e ".[lab]"                           # pandas, numpy, scipy, statsmodels, duckdb
```

- Layout: `lab/studies/*.py`, `lab/r/*.R`, `lab/sql/*.sql`; charts and scratch output go to `lab/out/` (gitignored).
- No R locally? Actions → **lab** → Run workflow with the study path. It runs on GitHub with
  R, SQL and the Python kit installed, and attaches `lab/out/` to the run.
- Need a table or column the warehouse doesn't have? Open a `div:data` + `handoff` issue.
- Studies that ask ESPN for old games one by one: keep the answers through `lab/fetched.py`, so a rerun takes a minute.
  Actions → **lab-data** → Run workflow adds new games to the shared copy.
- Bad lines (the file is the same in both desks): filter through `lab/lines.py` (`close_ok`, `open_ok`, `open_total_ok`, `clean`), which reads
  the game log's `line_flag`. Don't write a study's own line filter; ask Data to add a check instead.

Don't tune on the holdout. If you look at it and then change the study, the
holdout becomes explore data: say so in the write-up and wait for new games.
