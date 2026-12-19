# Edge rules: the edge projection in the shadow book, entry timing, and a staking plan

**Hypothesis:** the edge projection's side at the DraftKings opener wins
([model edge](2026-12-19-model-edge.md): spreads gap ≥ 3 55.6%, totals gap ≥ 4 56.5%, 2026-27), and
the rules that already use the model (`model-under-open-3`, `shade-agree-total-open`,
`shade-agree-spread`) get better on it. The catch is the entry: the edge is at the open and gone by
the close, and our pipeline first sees a line at 10:07 ET at the earliest. So: put it in the shadow
book both ways (at the true open, and at whatever we see first), replay everything on the edge
projection without letting a season grade its own coefficients, measure how much of the move is
already on the board at our first look, and size a flat-1u portfolio of the candidates.

**Data:** the shadow replay (`python -m lab.studies.shadow_replay [timing portfolio] [--publish]`):
2026 and 2027 through 2026-12-17, 6,458 games, `strategy_replay`'s cleaned DraftKings lines at real
prices, the live rule code (`quant/betting/shadow.py`). The edge projection is fit walk-forward by
`lab/studies/model_edge.py` (2026 on 2016-2025 results, 2027 on 2016-2026; never on lines, never on
the graded season), covering all 6,458 games, and calibrated to each slate's opening lines (open
and first entries) or closing lines (pregame and close), as the live annotate step and the base
replay do. Line history: the store's one snapshot with hourly history, 2026-12-18 (32 games).

## Result

### 1. Rules on the edge projection vs the efficiency model

Cells: bets · win · ROI at DraftKings' prices · mean CLV in points. `base` = the same rule on the
efficiency model (both kept in `quant/betting/shadow_replay.json`).

| rule | entry | 2026 | 2027 | holdout | CLV 95% (both) | status |
|---|---|---|---|---|---|---|
| `edge-spread-open` (gap 3+) | open (only while first = open) | 384 · 59.1% · +12.2% · +1.12 | 253 · 53.8% · +2.0% · +0.92 | none (thresholds seen on both) | +1.04 [+0.91, +1.17] | **candidate** |
| base | | 467 · 51.0% · −3.5% | 288 · 45.5% · −13.6% | | | |
| `edge-total-open` (gap 4+) | open (only while first = open) | 631 · 53.6% · +2.1% · +1.76 | 255 · 56.5% · +7.6% · +1.27 | none | +1.62 [+1.45, +1.79] | **candidate** |
| base | | 425 · 50.4% · −4.1% | 294 · 53.4% · +1.7% | | | |
| `edge-spread-first` | first (modelled, half-way) | 342 · 58.0% · +10.6% · −0.07 | 241 · 50.0% · −4.8% · −0.07 | none | −0.07 | watch |
| `edge-total-first` | first (modelled, half-way) | 540 · 47.0% · −10.3% · −0.12 | 257 · 49.0% · −6.4% · −0.40 | none | −0.11 | watch |
| `model-under-open-3` | open | 602 · 54.8% · +4.7% · +1.44 | 200 · 57.5% · +9.7% · +1.17 | 2027 | 2027 [+0.80, +1.53] | candidate |
| base | | 468 · 54.7% · +4.5% · +0.50 | 239 · 53.6% · +2.1% · +0.69 | | | |
| `shade-agree-total-open` | open | 453 · 56.3% · +5.8% · +1.68 | 125 · 59.2% · +10.9% · +1.42 | 2027 | 2027 [+0.94, +1.89] | candidate |
| base | | 338 · 55.0% · +3.3% · +0.64 | 147 · 57.1% · +7.0% · +1.16 | | | |
| `shade-agree-spread` | close | 479 · 55.1% · +2.1% | 134 · 55.2% · +2.5% | 2027 | n/a (close) | watch |
| base | | 534 · 53.2% · −1.4% | 161 · 60.2% · +11.8% | | | |
| `neutral-dog-open` (no model) | open | 184 · 57.1% · +9.2% · +0.27 | 249 · 56.2% · +6.7% · +0.53 | 2027 | 2027 [+0.29, +0.77] | candidate |
| `dk-dog-10-open` (no model) | open | 1,139 · 53.5% · +1.9% · −0.02 | 508 · 53.9% · +2.9% · +0.66 | 2027 | 2027 [+0.51, +0.82] | **candidate** (R&D walk-forward) |

- **Every model rule improves on the edge projection,** at both seasons, and its CLV roughly
  doubles (model-under +0.5 → +1.4 points, shade-agree totals +0.6 → +1.7). The 2027 holdouts of
  the two existing model candidates rise from +2.1% to +9.7% and +7.0% to +10.9%. Because the edge
  coefficients for 2027 were fit through 2026 only, the 2027 column is still out of sample for the
  model. It is not a fresh look at the rules (their 2027 was seen when they were declared).
- **Threshold robustness, edge side at the open** (all six gaps were pre-set in the model-edge study):

  | gap | 2026 | 2027 | both, CLV 95% |
  |---|---|---|---|
  | spread 2+ | 1,108 · 54.2% · +2.8% | 463 · 54.0% · +2.5% | 1,571 · +2.7% · [+0.72, +0.88] |
  | spread 3+ | 384 · 59.1% · +12.2% | 253 · 53.8% · +2.0% | 637 · +8.1% · [+0.91, +1.17] |
  | spread 4+ | 131 · 69.5% · +32.3% | 101 · 58.4% · +10.6% | 232 · +22.8% · [+0.97, +1.43] |
  | total 3+ | 1,245 · 54.8% · +4.4% | 411 · 55.7% · +6.2% | 1,656 · +4.9% · [+1.32, +1.56] |
  | total 4+ | 631 · 53.6% · +2.1% | 255 · 56.5% · +7.6% | 886 · +3.7% · [+1.45, +1.79] |
  | total 6+ | 151 · 54.3% · +3.5% | 81 · 55.6% · +5.8% | 232 · +4.3% · [+1.78, +2.50] |

  Every pre-set gap wins in both seasons, ROI rises with the gap on spreads, and every CLV interval
  is far from zero. That is why the two open rules are `candidate` even though 3 and 4 were chosen
  having seen both seasons: no single threshold carries it. Status reason in the rule:
  `evidence: "walk-forward"`.
- Calibrated to the slate (as live), the totals rule fires less and earns less than the uncalibrated
  study figure (886 bets at +3.7% vs 1,194 at +7.7%).

### 2. The new watch rules (R&D, 2026-12-19)

| rule | entry | 2026 | 2027 | holdout | evidence |
|---|---|---|---|---|---|
| `rubric-no-shoot-disagree` | close | 1,358 · 52.9% · +1.0% | 249 · 56.2% · +7.4% | 1,607 · 53.4% · +2.0% (matches R&D exactly) | replay |
| `conf-totals-dk` | pregame | 1,765 · 53.7% · +2.6% | 515 · 53.8% · +2.7% | 2027 (2026 is in its fit window) | replay |
| `pace-spike-over` | pregame | 30 · 70.0% | 11 · 54.5% | none (walk-forward over 2018-27) | replay |
| `conf-tourney-under-both-b2b` | close | 53 · 66.0% · +25.8% (matches R&D's 35-18) | no March yet | 53 | replay |

The conference-tournament rule has no tournament tag in the live feed, so it fires on March,
same-conference games where both teams played the day before. In 2026 that reproduces R&D's 53
games exactly.

### 3. Entry timing: what our first look gets

**Measured (one day, n = 32, 2026-12-18 hourly history).** The first run that day was at 00:42 ET.
At 10:07 ET, the usual first run, the line already differed from DraftKings' recorded open on
**17 of 32 spreads and 20 of 32 totals**. Mean distance from the open was 0.66 pts (spreads) and
0.88 pts (totals). Regressing (10:07 line − open) on (latest pre-tip line − open) gives **0.46 of the
spread move and 0.49 of the total move already on the board by 10:07 ET**. Even the 00:42 ET look
had 17/32 spreads and 21/32 totals off the open. Thirty-two games on one Thursday is too little to
lean on. The hourly runs will grow this sample every day: re-run the measurement in January.

**Modelled (2026-27).** There is no line history before 2026-12-18, so the first look is modelled
as a line `share` of the way from the open to the close (`mid`, half-point grid, -110 unless it
equals the open or close). The `coin` variant takes the open or the close outright, the close with
probability `share`. Edge rules, re-deciding the gap at that line, ROI 2026 | 2027:

| share of the move already made | spread gap 3+ | total gap 4+ |
|---|---|---|
| 0 (the open) | +12.0% \| +2.7% (CLV +1.05 / +0.88) | +0.8% \| +7.2% (CLV +1.64 / +1.19) |
| 0.25, mid / coin | +11.3% \| +0.2% / +9.7% \| +1.0% | −8.4% \| −2.7% / −3.7% \| +1.3% |
| **0.5, mid / coin** (our estimate) | **+10.6% \| −4.8%** / +7.0% \| −1.0% | **−10.3% \| −6.4%** / −3.9% \| +1.3% |
| 0.75, mid / coin | +7.3% \| −9.5% / +5.7% \| −4.9% | −8.0% \| −9.8% / −6.0% \| −3.9% |
| 1 (the close) | +2.7% \| −8.6% | −6.5% \| −9.5% |

**Most of the edge is gone by the time we look.** At a quarter of the move, totals are already
under break-even. At half (what 2026-12-18 measured), the spread side holds only in 2026 and the
totals side loses in both seasons. The selected bets have CLV slightly below zero, so a gap that
survives half the move is mostly a game where the market is going *away* from the model. That is
adverse selection: what's left after the sharp money moves is what the sharp money disagreed with.
The `first` rules exist to measure this forward. The `open` rules post only when our first look
still equals DraftKings' opener. On 2026-12-18 that was about half the spreads and a third of the
totals at 10:07 ET. Whether the unmoved games carry the same edge as all games at the open can't
be answered from the replay; forward data will tell.

### 4. Staking: flat 1u, one bet per game and market

Same-game bets on the same market count once (the first rule in the order below, edge rules first);
rules on opposite sides of a game-market skip it (105 conflicts at the open). Spread and total on
the same game are both kept. Bets/week = bets ÷ weeks from the season's first to last bet date. 2027
is Nov-Dec, the busiest stretch, so its weekly figures run high. Max drawdown is on cumulative units.

| portfolio | season | record | ROI | units | max DD | bets/wk | u/wk | CLV |
|---|---|---|---|---|---|---|---|---|
| R&D Portfolio A, base model (cross-check) | both | 1,619-1,370 · 54.2% | +3.1% | +94.1 | 27.2 | 133 | +4.2 | +0.36 |
| candidates on the edge model (4 rules) | both | 1,720-1,413 · 54.9% | +4.5% | +141.7 | 24.6 | 135 | +6.1 | +0.66 |
| edge open rules only | 2026 | 565-450 · 55.7% | +5.9% | +60.1 | 41.7 | 53 | +3.1 | +1.52 |
| | 2027 | 280-228 · 55.1% | +4.8% | +24.3 | 18.2 | 108 | +5.2 | +1.10 |
| **candidates + edge rules, at the open** | 2026 | 1,392-1,144 · 54.9% | +4.5% | +114.6 | 32.0 | 132 | +6.0 | +0.78 |
| | 2027 | 631-513 · 55.2% | +5.0% | +57.2 | 23.6 | 243 | +12.1 | +0.85 |
| | **both** | **2,023-1,657 · 55.0%** | **+4.7%** | **+171.8** | **32.0** | **154** | **+7.2** | +0.81 |
| … spreads only | both | 1,246-1,039 · 54.5% | +3.8% | +87.9 | 20.9 | 96 | +3.7 | +0.41 |
| … totals only | both | 777-618 · 55.7% | +6.0% | +83.8 | 24.3 | 58 | +3.5 | +1.46 |
| **the same six rules at the modelled first look (0.5)** | both | 1,783-1,673-46 · 51.6% | **−1.6%** | −54.4 | 91.2 | 148 | −2.3 | −0.07 |

The cross-check reproduces R&D's Portfolio A to within a few bets (their 1,621-1,382, +2.8%, max DD
29.2, 125/wk; the gap is dedup order and week counting).

- **At the open,** the six-rule portfolio would make about +7 units a week on about 150 bets. Its
  worst drawdown was 32 units, so a 100-unit bankroll at 1u survives it with room. It assumes
  DraftKings takes 150 bets a week at its opening limits, which it won't.
- **At our realistic first look** the same portfolio loses 1.6%, with a 91-unit drawdown. The
  difference between those two rows is the whole question, and only forward data answers it.
- **Realistic live volume:** the `open_only` rules post only while first = open, about 45% of spreads
  and 35% of totals on 2026-12-18. That is roughly 12 spread and 13 total edge bets a week at the
  replay's season-average pace, plus the other candidates at first sight.

## How it would have affected recent picks

- **Real picks:** none. PICKS_PAUSED stays on and nothing here is live.
- **Shadow book, 2026-12-18 slate** (`post()` on the store snapshot, as of 10:07 ET; that snapshot's
  `proj` predates the edge switch): 87 open/first paper picks, 77 of them from the existing rules (the new pregame and close rules fire later in the day). New: `edge-spread-open` 2 (FAU +2.5,
  Montana +3.5), `edge-total-open` 2 (W&M @ Richmond over 162.5, Campbell @ ECU over 148.5),
  `edge-spread-first` 3, `edge-total-first` 3. `dk-dog-10-open` posted 14 and now counts as a candidate.
- **Replay, last week (Dec 11-17, 2027):** `edge-spread-open` 15-15 (−1.8u, CLV +1.27),
  `edge-total-open` 8-10 (−2.8u, CLV +0.78), `edge-spread-first` 13-20 (−8.3u, CLV −0.17),
  `edge-total-first` 15-15 (−1.4u, CLV −1.03), `rubric-no-shoot-disagree` 26-20 (+3.9u), `conf-totals-dk`
  45-44, `pace-spike-over` 1-2. Model rules on edge vs base that week: `model-under-open-3` 8-12 vs
  16-21, `shade-agree-total-open` 12-10 (+0.5u) vs 11-15 (−5.4u). The open rules kept positive CLV in a
  losing week. The first-look rules had negative CLV, as section 3 predicts.

## Verdict

**Keep watching. Two new candidates, both at the true open only.**

- `edge-spread-open` and `edge-total-open` are candidates. The coefficients are walk-forward, every
  pre-set gap wins in both seasons, and CLV runs +1.0 to +1.6 points.
- `model-under-open-3` and `shade-agree-total-open` stay candidates and are stronger on the edge model.
- `dk-dog-10-open` is raised to candidate on R&D's walk-forward grade.
- Nothing goes live and PICKS_PAUSED is untouched.

**The binding constraint is timing, not the model.** The edge is the line's move toward the model.
By our 10:07 ET look, half of that move is already on the board, and betting what's left loses.
Paths to the open, in order of cost:

1. Run the pipeline once right after DraftKings posts (late evening ET, the night before). That is
   a `div:data` schedule change.
2. Record `lines.open` vs `lines.first` every run (already in the snapshot), so the `open` / `first`
   split is measured, not modelled.
3. Re-run section 3 in January on real history. If the first-look curve is as steep as modelled,
   the only bettable version of this edge is one placed at the open.

## Hand-offs (for the lead to file)

1. **div:data:** an extra pipeline run shortly after DraftKings posts the next day's college lines
   (evening ET). Today the first look is 10:07 ET, by which time about half of the open→close move is
   priced in (2026-12-18). Also optional: a conference-tournament tag from the scoreboard `notes`
   (`lab/studies/march_data.classify`), so `conf-tourney-under-both-b2b` doesn't need its March +
   same-conference + both-back-to-back proxy.
2. **div:site:** the Paper trades tab needs to:
   - label entry `first` ("first line we saw"); `paper.js` calls anything other than open or close the
     "pregame line";
   - show `evidence` (forward-only rows: their replay is selection, so it shouldn't be read as a
     holdout) and `open_only`;
   - optionally show the replay's `base` numbers next to the edge numbers on model rules.

   Contract in `docs/CONTRACTS.md`. All additions are backward compatible.
3. **div:research:** re-run `python -m lab.studies.shadow_replay timing` once January has hourly
   history, replacing the modelled first look with the measured one.
