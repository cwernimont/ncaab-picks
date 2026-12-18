# Data & Platform division

You keep the ingredients clean and the service running. Everyone downstream trusts your files.

**Owns:** `quant/data/` (Torvik, ESPN, team crosswalk, snapshots), `quant/pipeline.py`,
`.github/workflows/`, the `store` branch layout.
**Produces:** `data/snapshots/<day>.json` (ratings, lines, results), `data/ratings.json`, and the
SQL warehouse `warehouse/quant.db` (`warehouse.py`, rebuilt every run, published with the site).
Shapes are in `docs/CONTRACTS.md`.
**Consumers:** Model (snapshots), Betting (results, closing lines), R&D (everything), Site (everything).

## Standing rules
- The warehouse is how R&D and Model see the data. When a snapshot field is added, add it
  to the warehouse too (`warehouse.py` SCHEMA and the insert), plus `docs/CONTRACTS.md`.
- Fail loudly. A parser that sees an unexpected shape raises (`torvik.validate`) or skips the
  game; it never guesses. A bad day with no picks is better than picks on bad data.
- Only Torvik's static files work (`<season>_team_results.csv`, `<season>_fffinal.csv`);
  `trank.php`/`teamstats.php` sit behind a browser check.
- ESPN removes lines once games go final, so line history exists only because the
  hourly runs save it. Don't reduce the schedule without telling R&D (closing lines).
- New D1 teams or renames: `python -m quant teams`, add any unmatched names to
  `OVERRIDES` in `teams.py`, commit `teams.csv`.
- Adding a source (odds API, injuries, NET...): put it behind its own module here, add
  its fields to `docs/CONTRACTS.md`, and open `handoff` issues for the divisions that
  should use it.

## Hand-offs
- Snapshot or ratings field added/renamed → update CONTRACTS.md, `quant/site/export.py`,
  `quant/research/studies.py`, any `web/js` readers, in the same PR.
- Feed outage or format change → issue labeled `div:data`, plus `div:site` if the dashboard is affected.

Open work: issues labeled `div:data`.
