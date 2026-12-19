# Line movement: predicting DraftKings' open→close move, and what it says about the opener

**Hypothesis:** every opener rule that wins does so because the line later moves toward our side
([edge rules](2026-12-19-edge-rules.md), [model edge](2026-12-19-model-edge.md)). So model the move
directly from what is known when the line opens. The opener is hung off a generic number and fixed by
limit-capped sharp money, and *which* openers get fixed should be predictable. Expected: low-attention
games with big gaps move most, high-attention games carry public money that moves against the number,
and the opener's own juice tells you where the book expects action. A predictor of the move should pick
better opener bets than the plain gap thresholds (`edge-spread-open` gap 3+, `edge-total-open` gap 4+).

**Data:** `python -m lab.studies.line_movement [describe models rule luck verify]` (about 1 minute once
`shadow_replay`'s caches exist). DraftKings 2026 and 2027 through 2026-12-17, the only seasons with
openers: 5,478 spread rows and 5,980 total rows (one per game and market, inside the desk's guardrails).
Lines are `strategy_replay`'s cleaned rows. The `line_flag` column isn't in the store's game log yet.
The edge projection is fit walk-forward (2026 on 2016-25, 2027 on 2016-26) and calibrated to each
slate's openers, as in `shadow_replay`. The efficiency and four-factor projections come from the same
fit.

- **Target:** side = the edge model's side at the open. `move` = points the line moved toward that side
  from open to close. `cover` = result against the open from that side.
- **Features (all known at the open):**
  - the edge gap, the efficiency gap, and four-factor minus efficiency;
  - opener skew (implied probability of our side's price minus the other's) and vig;
  - spread or total size, favorite or dog, home, neutral, conference game;
  - attention: power conference (ACC, B12, B10, SEC, BE), our power rank top 25 (no AP rank in the
    game log), and 25 brand programs fixed before looking;
  - ATS streak and rate (totals: the teams' over trend);
  - day of week, weekend, slate size, days since Nov 1;
  - for the linear models, gap × attention / weekend / season-day / slate.
- **Walk-forward blocks:**
  - B1 = 2026 Nov-Dec (986 spread / 1,182 total rows)
  - B2 = 2026 Jan-Apr (3,432 / 3,490)
  - B3 = 2027 Nov-Dec (1,060 / 1,308)
- **Folds:**
  - Fold 1 trains on B1 and tests B2. This is the explore fold: every choice was made here.
  - Fold 2 trains on B1+B2 and tests B3. This is the holdout.
- **Models:** linear move-on-gap; ridge on everything (α 50); L2 logistic for "moves ≥ 1 toward us"
  (C 0.05); HistGradientBoosting (depth 3, 150 iterations, leaf 60); ridge on the features the live
  shadow view has (`ridge-view`); and a pre-specified 3-term `compact` score (gap, gap × season-day,
  skew). For comparison, a ridge fit to the cover itself (`ridge-cover`).

**Holdout discipline, stated plainly:** the first run printed both folds at once. Before reading fold 1,
I saw the last lines of the totals holdout (the gradient-boosting split of the gap rule). All model
choices and the score cuts below were then made on fold 1 alone. The "efficiency part vs extra part"
decomposition (section 3) came from the sign of `base_gap` in the ridge fitted on B1+B2 (training data).
Its 1.5-point cut was written into the script before the first look at any split. B3 was its first and
only look, but B3 had already been seen for the movement models, so treat section 3 as a second-look
result.

## Result

### 1. The move is predictable, mostly from our own gap

Share of the gap the market closes (`move = a + b·gap`): spreads b = 0.17 (B1), 0.37 (B2), 0.23 (B3);
totals 0.16, 0.40, 0.19. **The market closes about a fifth of our gap in Nov-Dec and about two fifths
from January on.**

Mean move toward the edge side (2026, explore), by gap:

| gap | spread n · move · moves ≥ 1 | total n · move · moves ≥ 1 |
|---|---|---|
| 0-1 | 1,905 · +0.12 · 34% | 1,406 · +0.24 · 45% |
| 1-2 | 1,405 · +0.42 · 45% | 1,123 · +0.61 · 50% |
| 2-3 | 724 · +0.71 · 52% | 905 · +1.00 · 59% |
| 3-4 | 253 · +1.09 · 60% | 620 · +1.30 · 65% |
| 4-6 | 118 · +1.23 · 61% | 473 · +1.62 · 70% |

**Attention runs opposite to the hypothesis.** At gap 3+, spreads move +1.57 with both teams in power
conferences (n=103) and +0.98 with neither (248). They move +1.53 with a brand program (68) and +1.42
with a top-25 team (78). Totals show the same, weaker (power +1.62 vs +1.56; brand +2.12). Sharp money
fixes the high-limit games more, not less. Weekend slates move a little more than weekdays (+1.30 vs
+0.98 spreads).

**Opener skew predicts the move but not the result.** At gap 3+, spreads move +1.50 when DraftKings
already charges more for our side (skew > 0.02, n=138) and +0.65 when it charges less (65). Totals:
+1.85 vs +0.97. The correlation of skew with the move is +0.18 to +0.20 on spreads in every block. Its
correlation with the cover at the opener is −0.01 to +0.09. The juice already prices the move it
predicts.

Out-of-sample correlation of each predictor with the move, and with the cover at the opener:

| predictor | spread B2 (explore) move / cover | spread B3 (holdout) | total B2 (explore) | total B3 (holdout) |
|---|---|---|---|---|
| gap alone | +0.270 / +0.041 | +0.208 / +0.052 | +0.294 / +0.047 | +0.145 / +0.016 |
| ridge (all) | **+0.333** / +0.074 | **+0.332** / **+0.109** | **+0.308** / +0.060 | +0.154 / +0.066 |
| logistic (≥1 toward us) | +0.326 / +0.062 | +0.230 / +0.075 | +0.302 / +0.054 | +0.140 / +0.061 |
| gradient boosting | +0.248 / +0.064 | +0.279 / +0.093 | +0.292 / +0.047 | +0.171 / +0.035 |
| ridge-view (live features) | +0.300 / +0.057 | +0.260 / +0.082 | +0.228 / +0.060 | +0.127 / +0.061 |
| compact (gap, gap×day, skew) | +0.309 / +0.067 | +0.264 / +0.096 | +0.291 / +0.040 | **+0.194** / +0.034 |
| ridge fit to the cover | +0.168 / +0.019 | +0.295 / +0.082 | −0.239 / −0.018 | −0.003 / +0.060 |

- **Spreads:** the full ridge lifts the holdout move correlation from 0.21 (gap) to 0.33.
- **Totals:** nothing beats the gap by much. Gradient boosting never beats the linear models on spreads.
- **Fitting the result directly** (`ridge-cover`) is worse than fitting the move on explore in both
  markets. The move is a far less noisy target than the cover.

### 2. Betting the predicted move at the opener: small gains on spreads, none on totals

Volume matched to the gap rule (the top N games by each predictor, N = the gap rule's bet count), at
DraftKings' opening prices:

| | spread B2 (n=200) | spread B3 (n=243) | total B2 (n=461) | total B3 (n=258) |
|---|---|---|---|---|
| gap rule | 61.0% · +15.2% · CLV +1.41 | 53.5% · +1.5% · +0.95 | 56.2% · +7.1% · +2.16 | 56.6% · +7.8% · +1.22 |
| ridge | 61.5% · +15.3% | **56.8% · +6.1%** · +1.10 | **59.0% · +12.3%** | 54.7% · +3.7% |
| logistic | 64.0% · +20.5% | 56.4% · +5.7% | 55.3% · +5.3% | 55.0% · +4.3% |
| gradient boosting | 59.0% · +10.1% | 54.7% · +2.1% | 55.5% · +5.9% | 56.2% · +7.0% |
| ridge-view | 58.5% · +9.0% | 56.4% · +5.0% | 57.7% · +9.7% | 57.0% · +7.6% |
| compact | 59.5% · +10.7% | 56.8% · +5.9% | 56.2% · +7.0% | 57.4% · +8.6% |

ROI intervals are ±12-13% on spreads and ±9-12% on totals. **No predictor beats the gap rule by more
than its noise.** Every linear predictor is +3 points of win rate on the spread holdout (all four agree),
and nothing gains on totals.

Within the gap rule's games, split at the predictor's median in the same block (not implementable,
because the median is the test block's own):

| | spread B2 above / below | spread B3 above / below | total B2 above / below | total B3 above / below |
|---|---|---|---|---|
| ridge | 67.0% / 55.0% (100 each) | 59.0% / 47.9% (122/121) | 58.4% / 53.9% (231/230) | 56.6% / 56.6% (129) |
| ridge-view | 66.0% / 56.0% | 61.5% / 45.5% | 60.6% / 51.7% | 59.7% / 53.5% |
| compact | 65.0% / 57.0% | 57.4% / 49.6% | 58.9% / 53.5% | 55.0% / 58.1% |

Spreads split the same way in both folds, and totals don't.

**Frozen compact score as a rule.** The coefficients are fit on the training block. The filter cut is
the median score of the training block's gap-rule games.

- **Cuts in points don't transfer.** The score has a season-day term, so a cut learned on Nov-Dec passes
  nearly every January game: the fold-1 cut of 0.74 kept 197 of 200.
- **Fold 2:** coefficients a −0.051, gap 0.165, gap × day/30 0.045, skew 10.245; cut 1.02.
  - Spreads, B3: 43-27 (61.4%, +14.4% ±21.4%, CLV +1.39, 15 bets/week) above the cut vs 87-86
    (−3.7%) below.
  - Totals: dead. Above the cut 6-6; a stand-alone score ≥ 1.5 went 27-34.

### 3. Where the move comes from: the opener has our efficiency number, not our luck adjustment

The `edge` gap splits into the efficiency model's gap (`base`) and the rest (`extra`). The rest is the
3P-luck, four-factor and totals terms. OLS of move and cover-at-open on the two parts, points per point:

| | move: efficiency part | move: extra part | cover: efficiency part | cover: extra part |
|---|---|---|---|---|
| spread B1 (986) | +0.14 | **+0.43** | +0.21 | **+1.16** |
| spread B2 (3,432) | +0.33 | **+0.53** | +0.33 | **+1.00** |
| spread B3 (1,060) | +0.22 | **+0.47** | +0.40 | **+1.08** |
| total B1 (1,182) | +0.08 | **+0.48** | +0.28 | +0.39 |
| total B2 (3,490) | +0.30 | **+0.55** | +0.42 | +0.58 |
| total B3 (1,308) | +0.17 | **+0.31** | +0.11 | +0.36 |

In all six block-market cells, the extra part moves the line 1.5-6 times as much as the efficiency part.
On spreads, the result moves about one point per point of extra gap. **DraftKings' opener already
carries an efficiency number like ours. What it misses, and what the sharp money and the result later
confirm, is the luck/four-factor correction.** That is the mechanism behind the opener edge, and it
names the bet: the gap rule where enough of the gap is the extra part.

Gap rule split by the extra part, at DraftKings' opener (the 1.5 cut was set before the first look; the
other cuts are for robustness):

| | B1 | B2 | B3 | all |
|---|---|---|---|---|
| spread gap rule, all | 184 · 57.1% · +8.9% | 200 · 61.0% · +15.2% | 243 · 53.5% · +1.5% | 627 |
| spread & extra ≥ 1.0 | 48 · 62.5% · +19.8% | 82 · 67.1% · +27.2% | 64 · 62.5% · +18.9% | 125-69 · 64.4% · +22.6% · CLV +1.41 |
| **spread & extra ≥ 1.5** | 28 · 53.6% · +2.6% | 53 · 69.8% · +32.3% | 38 · 65.8% · +25.1% | **77-42 · 64.7% · +23.0% ±16.4% · CLV +1.43** |
| spread & extra < 1.5 | 156 · 57.7% | 147 · 57.8% | 205 · 51.2% · −2.8% | |
| total gap rule, all | 157 · 48.4% · −7.7% | 461 · 56.2% · +7.1% | 258 · 56.6% · +7.8% | 876 |
| total & extra ≥ 1.0 | 86 · 48.8% | 345 · 58.6% · +11.6% | 121 · 61.2% · +16.7% | 318-234 · 57.6% · +9.9% · CLV +2.07 |
| **total & extra ≥ 1.5** | 72 · 50.0% · −4.6% | 307 · 57.0% · +8.7% | 94 · 60.6% · +15.6% | **268-205 · 56.7% · +8.0% ±8.5% · CLV +2.20** |
| total & extra < 1.5 | 85 · 47.1% · −10.3% | 154 · 54.5% · +3.9% | 164 · 54.3% · +3.3% | |

- The extra ≥ 1.5 side beats the rest of the gap rule in 5 of 6 block-market cells. The exception is
  spreads in B1, which has only 28 bets.
- It shows in the line too: spread CLV +1.43 vs +0.77 to +1.33.
- On its own (extra ≥ 1.5 on the side it points to, no gap rule) spreads win 58.2% (189), 55.2% (467)
  and 55.2% (268). Totals run 51.5%, 54.3% and 52.4%.

## The rule (standard library, in `shadow.py`'s Rule format)

The code lives in `lab/studies/line_movement.py` (`PROPOSED`). `verify` runs it through `shadow.view` /
`shadow.fire` and reproduces the numbers above. The rules need two view keys the live book doesn't
have: `m_eff` / `t_eff`, the efficiency projection calibrated to the same slate.

```python
def _edge_luck(market, gap, extra=1.5):
    """Edge side at the opener, gap `gap`+, of which `extra`+ points come from the edge model's 3P-luck,
    four-factor and totals terms rather than the efficiency model."""
    edge = _edge(market, gap)
    def pick(g):
        s = edge(g)
        if s is None:
            return None
        sg = 1 if s in ("home", "over") else -1
        if market == "spread":
            e, e_eff = g["m"] + g["line"]["home_spread"], g["m_eff"] + g["line"]["home_spread"]
        else:
            e, e_eff = g["t"] - g["line"]["total"], g["t_eff"] - g["line"]["total"]
        return s if abs(e) - sg * e_eff >= extra else None
    return pick

Rule("edge-luck-spread-open", "Edge spread side at the opener, gap 3+, 1.5+ of it from luck/four-factor terms",
     "spread", "open", _edge_luck("spread", 3), LINE_MOVE, "2026-2027", evidence="walk-forward", open_only=True)
Rule("edge-luck-total-open", "Edge total side at the opener, gap 4+, 1.5+ of it from luck/four-factor/totals terms",
     "total", "open", _edge_luck("total", 4), LINE_MOVE, "2026-2027", evidence="walk-forward", open_only=True)
```

Third rule, spreads only, needs nothing new in the view: `move-score-spread-open`. It bets the edge
spread side at the opener when the gap is 3+ and
`−0.051 + 0.165·gap + 0.045·gap·(days since Nov 1)/30 + 10.245·skew ≥ 1.02`. Skew is our side's opener
implied probability minus the other side's. Code: `_move_score_spread`.

| rule | B1 | B2 | B3 | all | CLV | bets/wk (B3, Nov-Dec) |
|---|---|---|---|---|---|---|
| `edge-luck-spread-open` | 15-13 | 37-16 | 25-13 | 77-42 · 64.7% · +23.0% | +1.43 | 8 |
| `edge-luck-total-open` | 37-36 | 175-132 | 57-37 | 269-205 · 56.8% · +8.2% | +2.20 | 23 |
| `move-score-spread-open` | 30-25 (in-sample) | 90-49 (in-sample) | **43-27 · +14.4%** | 163-101 · 61.7% · +15.6% | +1.40 | 15 |

The `move-score` coefficients and cut were fit on B1+B2, so only its B3 is out of sample. The `edge-luck`
rules fit nothing. The edge projection behind every column is walk-forward, but the cut and the
decomposition were chosen in this study.

Live volume would be lower. These are `open_only` rules, so they post only while our first look still
equals DraftKings' opener. On 2026-12-18 that was about 45% of spreads and 35% of totals at 10:07 ET
([edge rules](2026-12-19-edge-rules.md), section 3). That means about 3-4 spread and 8 total bets a week
in Nov-Dec, fewer from January.

## Verdict

**Keep watching.**

- **The move is predictable:** the holdout correlation on spreads is 0.33 vs 0.21 for the gap alone.
  Predicting it beats predicting the result.
- **Movement models barely improve the bets.** At matched volume they add about 3 points of win rate on
  the spread holdout (within ±12% ROI noise) and nothing on totals. Gradient boosting adds nothing over
  the linear models.
- **The useful output is the mechanism:** the opener has our efficiency number, so the opener edge is
  our luck/four-factor correction.
- **Gap-rule bets that are mostly correction beat the rest** in 5 of 6 cells.
  - `edge-luck-spread-open`: 64.7% on 119 bets.
  - `edge-luck-total-open`: 56.8% on 474.
  - Both are under 300 bets on any single holdout (38 and 94 on B3). That is noise-level evidence that
    happens to have a reason. Paper-trade them, don't stake them.
- **Dead:**
  - "Low-attention games move more": the reverse is true.
  - Opener skew as a betting signal: it predicts the move but the juice already prices it.
  - The compact score on totals.
  - Gradient boosting.
  - Fitting the cover directly.

**What would change this:** about 200 forward `open_only` bets on `edge-luck-spread-open` (a season at
3-4 a week) and January-March 2027 for the totals. If the extra part keeps loading 2-5× the efficiency
part on the move, that is the market telling us the luck adjustment is the edge, worth weighting more
in the projection we bet at the opener.

## Hand-offs (for the lead to file)

1. **div:betting (+ div:model for the field):**
   - Add the efficiency projection, calibrated to the same slate, to the shadow view (`m_eff`, `t_eff`).
     The snapshot would need `proj.eff_margin` / `proj.eff_total`, or Betting recomputes it from the
     snapshot's ratings.
   - Then add `edge-luck-spread-open` and `edge-luck-total-open` as `watch`, `open_only`.
   - Optionally add `move-score-spread-open` (needs no new field).
   - Code and numbers are above and in `lab/studies/line_movement.py`.
2. **div:model:** the decomposition says the market closes 0.43-0.53 of the extra part of our spread gap
   and 0.14-0.33 of the efficiency part, and the result covers about 1 point per point of extra part.
   That is evidence for a larger opener-entry weight on the luck/four-factor terms than on the
   efficiency gap, if Model ever splits MODEL_WEIGHT by entry. No setting change proposed.
3. **div:research:** re-run `python -m lab.studies.line_movement` after January 2027 (B3 grows into a
   second Jan-Mar block) and once the store's game log carries `line_flag`.
