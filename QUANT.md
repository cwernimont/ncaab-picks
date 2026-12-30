# The Quant

The Quant is a sports betting research company. It runs one **desk per sport**, and each desk
is its own repository:

```
                                   The Quant
                  (this charter · shared conventions · one web page)
                                       │
            ┌──────────────────────────┴──────────────────────────┐
     NCAAB desk                                             NBA desk
     cwernimont/ncaab-picks                                 cwernimont/nba-picks
     college basketball, Nov-Apr                            NBA, Oct-Jun
            │                                                       │
   Data · Model · Betting · R&D · Site                   Data · Model · Betting · R&D · Site
```

A desk works on its own schedule, with its own issues, branches, data and releases. Work on
one desk never waits for the other. What makes them one company is the same mission, the same
organization, the same rules for money, the same data shapes and **one dashboard page** with a
sport toggle.

This file is shared. It is **identical in every desk's repository**. Change it in every desk in
the same week, with the same text, and link the PRs to each other.

## Sports

| Sport | Desk repository | Season | Status | ESPN feed |
|---|---|---|---|---|
| NCAAB (men's college basketball) | `cwernimont/ncaab-picks` | Nov-Apr | paper trading; real picks paused | `basketball/mens-college-basketball` |
| NBA | `cwernimont/nba-picks` | Oct-Jun | paper trading; real picks paused | `basketball/nba` |

Adding a sport means adding a desk repository built the same way (start from the newest desk),
a row here, and an entry in `SPORTS` (`quant/config.py`) and `web/js/sports.js` in **every**
desk.

## What every desk does

The mission is the same at every desk: **find edges in our own research, prove them on paper at real
prices, and only then put money behind them.**

1. **Data & Platform** collects the sport's games, box scores and DraftKings lines from ESPN,
   keeps the full history (`data/games/<season>.csv`) and runs the service on GitHub Actions.
2. **Model** turns our own ratings (computed from box scores, never bought) into fair
   numbers.
3. **Betting desk** paper-trades every research rule at real prices in the shadow book, and
   later places real picks from the rules that have earned it.
4. **R&D lab** studies the history with a holdout protocol and writes up every study, the dead
   ends too.
5. **Site** publishes the sport's data for the shared dashboard.

The five divisions, their folders, their agents (`.claude/agents/`) and their `div:` labels have
the same names in every desk. A desk's `CLAUDE.md` is its org chart, and `docs/CONTRACTS.md`
holds its data shapes.

## The road to real money (every desk, every sport)

1. **Idea:** a hypothesis in `lab/IDEAS.md`, with a reason the market might miss it.
2. **Study:** explore on earlier seasons, look at the holdout once, write it up in
   `lab/findings/`.
3. **Paper:** a surviving rule joins the shadow book (`quant/betting/shadow.py`) on `watch`. It
   posts 1-unit paper picks at DraftKings' real price, graded and checked against the close.
4. **Candidate:** the replay holdout is clean, or forward paper results clear the bar
   (`SHADOW_PROMOTE`: closing-line value on 60+ bets, or ROI above 0 on 200+ bets). Closing-line
   value needs two 99% intervals above 0: the points gained, and what they are worth after the
   book's cut (`markets.value_at_close`).
   **Sharp first.** A sharp bettor is one whose numbers beat the close by more than the cut, so every
   rule is graded on it (`shadow.sharpness`: sharp, leaning, short, against; no grade under 20 bets), and
   a profit doesn't make a rule a candidate while the closing line says short or against. The desk is
   held to the same test over all its paper bets (`shadow.desk_sharp`, the Scoreboard tab).
   **History can block a rule, never promote it.** A rule replayed on 3+ seasons must be
   profitable over all of them together, and over the ones after it was found. A rule with
   fewer (every opener rule: ESPN has no openers before 2026) needs double: 120+ and 400+ bets.
   A rule that bets the close has no CLV check, so its profit must be a standard error above
   zero (`SHADOW_CLOSE_SE`: 13.5 units after 200 bets).
5. **Live:** only through the owner's PR, which adds the rule id to `LIVE_RULES` and sets
   `PICKS_PAUSED = False`. Nothing else turns on real money.

Evidence never moves between sports. An NCAAB finding is an NBA *hypothesis* until the NBA
desk proves it on NBA games.

## Shared conventions

These are the same in every desk, so that one page and one set of habits work across sports:

- **Sign conventions:** `margin` = home − away. `home_spread` is negative when home is favored.
  Home covers when `margin + home_spread > 0`. A pick's `line` is stated from the bettor's
  side. Prices are American odds. The betting day is the America/New_York date.
- **Seasons** are named by the year they end (2026-27 = 2027).
- **Same names for the same things:** `quant/` modules, CLI commands (`python -m quant run |
  lines | export | history | prior | warehouse | sql`), the `store` branch layout, the snapshot,
  ledger and shadow shapes, the warehouse tables and the site JSON files. A desk can *add*
  sport-specific fields (NBA: `proj.rest`, `season_type`; NCAAB: `proj.minor_post`, `wab`).
  Shared consumers (`web/`) must treat a field that only one desk has as optional.
- **Standard library only** in the live pipeline. The lab kit is optional.
- **Labels:** `div:data`, `div:model`, `div:betting`, `div:research`, `div:site`, `handoff`, and
  `quant` for work that touches every desk.

### Shared core: keep in step

These files do the same job in every desk. Fix a bug in one, fix it in all of them:

| Shared core | Why |
|---|---|
| `web/` (the whole dashboard) | one page serves every sport (below) |
| `quant/betting/markets.py`, `ledger.py`, `picker.py` | the money math and the ledger |
| `quant/betting/shadow.py` (everything but `RULES` and its helpers) | the paper book and the promotion bar |
| `quant/betting/alerts.py`, `.github/workflows/alerts.yml` | phone alerts |
| `quant/data/net.py`, `snapshots.py`, `linecheck.py`, `warehouse.py` | feed handling and line hygiene |
| `quant/research/studies.py`, `quant/site/export.py` (except `model_doc`) | the Research tab and the site JSON |
| `tests/test_money_math.py`, `tests/test_live_rules.py` | guards on real money |
| `tests/test_pages.py`, `tests/pages/`, `.github/workflows/ci.yml` | every page opened in a browser before a merge |

Sport-specific by design: `quant/config.py` values, `quant/data/espn.py` URLs, `teams.csv`,
`ratings.py` constants, `quant/model/edge.py`, the shadow `RULES`, and everything in `lab/`.

If keeping the copies in step becomes a burden, move the shared core into a package that both
desks install. Until then, copies with this table are simpler.

## One page: the dashboard

Each desk deploys its site to GitHub Pages (`https://cwernimont.github.io/<repo>/`). The
`web/` folder is the same in every desk. Its header has a **sport toggle** (`web/js/sports.js`):

- The page reads its home desk from `data/meta.json` (`sport`).
- Picking another sport loads that desk's data from the sibling path `../<repo>/data/` and
  redraws the same tabs (Today, Paper trades, Matchup, Teams, Scoreboard, Games, Call it,
  Performance, Pick history, Rubric, Research). On GitHub Pages every desk shares the same origin, so the browser reads
  them all from one page. Open one page and switch between sports with the toggle.
- `#today?sport=nba` links straight to a sport; the page remembers the last sport you picked.
- Served locally (`python -m http.server -d site`), only the home desk's data loads. Other
  sports show where their data comes from.

For the toggle to find a desk, that desk's Pages site must be live. A private repository
needs a GitHub plan that allows Pages on private repos.
