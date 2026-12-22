# Findings

One file per study, named `<YYYY-MM-DD>-<study>.md`, written whether the idea worked or not.

```markdown
# <Study name>
**Hypothesis:** what and why the market might miss it
**Data:** dates covered, games (explore / holdout)
**Result:** explore and holdout numbers with intervals; closing-line value if relevant
**Verdict:** promote / keep watching / dead
**Hand-off:** issue link, if promoted
```

## Index
- [2026-12-18 Betting backtest, two seasons](2026-12-18-betting-backtest.md): dead as configured; the closing line beats the model, MODEL_WEIGHT unsupported.
- [2026-12-18 Our own ratings from ESPN box scores](2026-12-18-own-ratings.md): promoted; replaces Torvik.
- [2026-12-18 Situations and market behavior](2026-12-18-situations-and-market.md): keep watching; 1,388 rules. Fading DK's opening neutral-site favorite held (56%/56%, CLV +1.6). ATS-skid teams are about 1 pt underpriced. Schedule spots are dead. Pre-2026 neutral spreads are often sign-flipped.
- [2026-12-18 Betting strategy: timing, price, staking, guardrails](2026-12-18-betting-strategy.md): keep watching; bet early, flat 1u, guardrails stay; model unders at the open HOLD (small), DraftKings-shade agreement THIN; two line-data problems found.
- [2026-12-18 Outlier hunt](2026-12-18-outlier-hunt.md): dead as a system (survivors = noise count, wild weights overfit); watching big home dogs, ATS contrarian, mid-major conference totals.
- [2026-12-18 Model review, 13 seasons](2026-12-18-model-review.md): HCA_EFF 0.012 and MODEL_WEIGHT 0.05 promoted; no structural compression; residual model dead, a few small outliers to watch.
- [2026-12-19 Shadow book](2026-12-19-shadow-book.md): keep watching; 24 leads paper-traded live at DraftKings prices. Clean-holdout candidates: neutral-site dog at the open, model under at the open, shade-agreeing totals at the open (CLV > 0 on holdout). Most 2027 "holdouts" on the board are selection. The #5 guard is mixed: a flag, not a filter.
- [2026-12-19 Model edge: 3P% luck, four factors, totals model, entry timing](2026-12-19-model-edge.md): edge projection promoted (beats efficiency on MAE and gap share, explore and holdout); bets at the DraftKings open win 55.6% spreads / 56.5% totals in 2026-27 (CI clear of zero), nothing at the close; seasonal weight schedule, damping, pace interaction dead.
- [2026-12-19 Edge portfolio, walk-forward](2026-12-19-edge-portfolio.md): dead as an edge search; re-deriving the scan each season wins 48-51% in every market, all seven mechanism families dead (F6 pace-spike over is 128 bets of noise). Shadow candidates hold up: dk-dog-10-open 55.1% walk-forward (3/3 blocks), candidate portfolio +2.8% at DK prices.
- [2026-12-19 March, every season with lines](2026-12-19-march.md): #6 round rules dead on 8 seasons; the conf-tourney favorite fade and back-to-back back reverse on the unseen 2015-23 sample; both-tired conf-tourney unders THIN (55.2% → 66.0%, n=53). Model: neutral-floor totals run 2-3 pts below the model; seeds add nothing. March closes are sign-clean; the flip trap is Nov-Dec and NIT/CBI/CIT.
- [2026-12-19 Rubric walk-forward](2026-12-19-rubric-walkforward.md): presets dead (50%); weights chosen on earlier seasons (TO/ORB/FTR only, defense 60%) 53.4% on 2026-27 (n=1,607), +2.0% at DK prices, no CLV. Keep watching, paper-trade.
- [2026-12-19 Edge rules: edge projection in the shadow book, entry timing, staking](2026-12-19-edge-rules.md): every model rule improves on the walk-forward edge projection; edge side at the true open is a candidate (spreads 57.0%, +8.1%; totals 54.4%, +3.7%; CLV +1.0/+1.6, every pre-set gap positive both seasons). By our 10:07 ET first look about half the move is priced (2026-12-18, n=32) and the modelled first-look version loses; candidate portfolio +4.7% at the open, −1.6% at first look. Timing is the constraint. Later: every rule skips NIT/CBI/CIT (88 replay bets, noise); on the refit edge model the six-rule opener portfolio is 55.1%, +4.9%, +180.9u (max DD 31.5); real picks from listed rules (`LIVE_RULES`, empty) and a go-live checklist + readiness ETAs.
- [2026-12-19 Line hygiene](2026-12-19-line-hygiene.md): promoted; ESPN's feed (not our parser) pins old neutral-site consensus spreads and ~1% of DK openers to the wrong team; the moneyline gives it away. One `line_flag` in the game log, a live guard in snapshots.
- [2026-12-19 Ratings recency and the 2027 prior](2026-12-19-ratings-recency.md): separate tempo/efficiency recency dead (current curve best); data-only 2027 prior promoted.
- [2026-12-19 Line movement](2026-12-19-line-movement.md): keep watching; the open→close move is predictable (spread holdout corr 0.33 vs 0.21 for the gap) but movement models add only ~3 pts of win rate on spreads, none on totals. Mechanism: the DK opener carries an efficiency number like ours; line and result load 2-5x more on the edge model's luck/four-factor part. Gap-rule bets with 1.5+ of that part: spreads 77-42 (64.7%), totals 269-205 (56.8%), thin. Attention and opener-juice ideas dead as bets.
- [2026-12-19 Availability: who played and the #5 phantom edge](2026-12-19-availability.md): #5 filter dead (the phantom move is ~0.3 pts; dropped edge bets won more); ESPN has no college injury or lineup data; no live field. Post-hoc lead: fade the team whose top-2 player sat last game, 56.9% (536) at the open, Jan–Mar 2026 only; forward test pre-registered for January 2027.
- [2026-12-21 Lab studies on the line flags (#24)](2026-12-21-line-flags.md): promoted (plumbing); every study reads `line_flag` through `lab/lines.py`. Shadow candidates and the edge portfolio unchanged within noise (edge-spread-open 56.8%, +7.8%; neutral-dog-open +6.3% → +5.6%); 2020-23 neutral closes keep a small excess of sign misfits, mostly real upsets.
- [2026-12-22 The opener edge with evening-before information](2026-12-22-honest-opener.md): promoted; only 5% of openers were still there at 10:07 AM when the paper book wrote its bets, but the edge holds with what was known when they posted (the six 54.5%, +3.9%). Luck rules (#29) are candidates: totals 58.2% (488), spreads 62.5% (120), every cut positive in both seasons. Opener bets now post when the quote appears.
- [2026-12-22 History as a gate](2026-12-22-history-gate.md): implemented; closing-line rules replayed back to 2015. A rule that lost over 3+ seasons, or since it was found, is blocked (no-eFG rubric, ATS skid dog, NEC home under), one with a shorter history needs 120 CLV and 400 ROI bets. Weak filter: most rules were picked on those seasons.
