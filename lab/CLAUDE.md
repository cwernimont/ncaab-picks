# R&D lab

The research division's workspace: try odd stat pairings, hunt for biases the market
misses, and prove or kill ideas with data. Nothing here touches live picks directly.

**Owns:** `lab/` (experiments) and `quant/research/` (studies that graduated to the dashboard).
**Consumes:** the full dataset: every D1 game in `data/snapshots/` (ratings, raw and calibrated
model lines, open/first/closing lines, results), the ledger, and `data/ratings.json`.
Get it locally with `git fetch origin store && git worktree add data store`.
**Feeds:** Model and Betting through evidence-backed `handoff` issues; Site through the Research tab.

## The protocol (why most "edges" are noise)

1. **Write the hypothesis first.** Add it to `IDEAS.md` with what you expect and why
   the market might miss it.
2. **Study it** in `lab/studies/<name>.py` using `lab/kit.py`. Every study splits games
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

## Run a study

```bash
python -m lab.studies.tempo_mismatch_totals
```

Don't tune on the holdout. If you look at it and then change the study, the
holdout becomes explore data: say so in the write-up and wait for new games.
