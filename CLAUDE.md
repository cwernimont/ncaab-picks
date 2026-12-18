# The Quant: how this repo is organized

An NCAAB betting-research shop, run as five divisions in one repository. Every
agent reads this file first, then the `CLAUDE.md` in the folder it's working in.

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
            ┌──────────── Data & Platform ────────────┐
 Torvik ──► │ ratings · schedule · lines · scores      │──► snapshots/<day>.json ─┐
 ESPN   ──► │ (quant/data)          runs pipeline.py   │                          │
            └──────────────────────────────────────────┘                          ▼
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

Data moves one way: data → model → betting → (research, site). No division
imports from a division downstream of it. The interfaces between divisions are
written down in [`docs/CONTRACTS.md`](docs/CONTRACTS.md). That file is the source of truth.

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

## Running it

```bash
python -m quant run [--date YYYY-MM-DD]   # whole pipeline, idempotent
python -m quant export                    # rebuild site/ only
python -m http.server -d site 8000        # dashboard
python -m pytest -q
git fetch origin store && git worktree add data store   # real data locally
```

Production runs hourly 10:07 AM to 11:07 PM ET on GitHub Actions (`.github/workflows/pipeline.yml`).
