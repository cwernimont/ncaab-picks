# Edge portfolio (#12): every lead and seven mechanism families, walk-forward

**Hypothesis:** single-rule scans found about as many survivors as chance gives, partly because
one explore/holdout split is a single draw, and partly because the leads were picked *after*
their holdout was seen. A real edge should win in most seasons when its rule is re-chosen each
season from earlier seasons only. So: (1) grade every lead on the Research-tab board and the
#12 / #25 leads walk-forward; (2) test seven mechanism-first families, each pre-registered in
`lab/IDEAS.md` (commit 84f13b7) before any number was run; (3) combine whatever survives into a
portfolio graded the same way, at DraftKings prices.

**Data:** ESPN game logs 2015-2027 through 2026-12-17 (`lab/features.py`, 43,172 games with a closing
spread; totals mostly from 2018), joined to the live-model replay (`lab/studies/strategy_replay.py`:
calibrated model at open and close, our ratings and ranks) and each season's preseason prior.
Cleaning as before: pre-2026 neutral spreads skipped, ~1% bad DraftKings opens blanked
(`strategy_replay.bad_open`), suspect 2015-23 consensus spreads dropped from spread bets. Prices:
DraftKings in 2026-27, -110 before. Study: `python -m lab.studies.edge_portfolio`
(`lab/out/edge_portfolio_rules.csv`, `_bets.pkl`, `_port.pkl`).

**Walk-forward units.** Closing-line rules: seasons 2016-2023, 2026, 2027 (totals from 2019), each
graded with the side, threshold and (for families) the rule set chosen on earlier seasons only.
Opening-line rules (DraftKings 2026-27 only): blocks 2026 Nov-Dec / Jan-Feb / Mar-Apr / 2027 Nov-Dec;
the first block is training only, so three test blocks. **Survival bar (pre-registered):** pooled
win rate above 52.38% with one-sided binomial p < 0.05, at least 60% of test units above 52.38%,
and 2027 not below 50%. BH q is over the 93 rules graded here.

**The selection caveat, stated once.** A board lead's *definition* was chosen on some seasons
(2015-23 for closing-line scan rows, 2026 for opening-line rows), and the board then kept the rows
that held on the holdout. Walk-forward can re-fit a lead's side and threshold, but not undo that
choice of feature or conference. For a board lead only the units after its definition window are
out of sample (the "OOS" column), and even those are flattered by the board's own selection on
them. The honest test of the *method* that produced the board is to re-run the selection itself
inside each training window. That is section 1, and it is the headline.

## Result

### 1. Re-derive the scan every season: nothing (the headline)

`wf_scan`: inside each training window, every numeric feature's top or bottom 20% × either side
(325 features plus the placebos; close-derived features barred at the open), ranked by train
z-score (n ≥ 300, train win > 52.38%); the top 1 or top 10 bet together on the next unit.

| Market | Top-1 rule, every unit | Top-10 union, every unit |
|---|---|---|
| spread, close (2016-2027) | 3,586-3,429 · 51.1% · ROI −2.4% · p 0.98 | 11,905-11,669 · 50.5% · −3.5% |
| spread, open (2026b-2027a) | 619-628 · 49.6% · −5.1% | 2,079-1,961 · 51.5% · −1.7% |
| total, close (2019-2027) | 3,074-2,944 · 51.1% · −2.5% | 9,803-9,671 · 50.3% · −3.9% |
| total, open (2026b-2027a) | 878-935 · 48.4% · −7.6% | 2,256-2,252 · 50.0% · −4.5% |

The same for conference totals (the board's main theme): **F1 union**, every conference ×
{conference game, home team, road team} × {over, under} whose earlier-season record beats 52.38%
with p < 0.10 vs 50%, bet together the next season: 4,955-4,794, 50.8%, −288u over 2019-2027,
above break-even in 2 of 7 seasons. A post-hoc variant (rank conferences by earlier under-rate,
bet the top/bottom 2, 3 or 5) went 50.8-53.0%, p ≥ 0.31. Conference under-rates do persist a bit
(correlation of each conference's under-rate 2018-23 vs 2026-27: 0.34, 32 conferences), but not
enough to pick next year's winners.

**What a forward bettor running the outlier scan each November would have made: nothing, in any
market, at either line.** The board's survivors are what selection leaves behind.

### 2. The board and #12 / #25 leads, walk-forward

Win-loss over every test unit; OOS = units after the lead's definition window. 2027 = Nov-Dec only.

| Lead | Line | All test units | ROI | p | Units > BE | OOS record | Per unit |
|---|---|---|---|---|---|---|---|
| NEC road team → under | close | 229-158 · 59.2% | +12.9% | 0.004 | 4/5 | 2026-27: 159 · 60.4% · +15.2% | 21:30-20 22:46-45 23:57-30 26:68-48 27:28-15 |
| MAAC conference game → under | close | 336-253 · 57.0% | +8.9% | 0.013 | 4/6 | 152 · 63.8% · +21.9% | 20:68-47 21:45-40 22:66-53 23:60-58 26:91-48 27:6-7 |
| Summit home → over | close | 316-241 · 56.7% | +8.3% | 0.022 | 5/6 | 125 · 54.4% · +4.0% | 20:59-48 21:53-26 22:68-54 23:68-56 26:48-53 27:20-4 |
| MAAC home → under | close | 448-399 · 52.9% | +1.0% | 0.40 | 4/7 | 197 · 64.5% · +23.1% | 19:66-74 20:59-79 ... 26:104-52 27:23-18 |
| MAAC road → under | close | 507-444 · 53.3% | +1.8% | 0.29 | 4/7 | 233 · 57.1% · +9.1% | 19:69-91 ... 26:108-65 27:25-35 |
| Big South home → over | close | 337-302 · 52.7% | +0.7% | 0.44 | 4/6 | 134 · 60.4% · +15.4% | 20:58-79 ... 26:64-43 27:17-10 |
| NEC home → under | close | 159-132 · 54.6% | +4.4% | 0.24 | 3/5 | 108 · 52.8% · +0.9% | 27:6-15 |
| Ivy road → away | close | 318-273 · 53.8% | +2.8% | 0.26 | 4/7 | 129 · 56.6% · +8.6% | |
| Home dog 12+ → home | close | 329-274 · 54.6% | +4.1% | 0.15 | 6/8 | 105 · 58.1% · +10.7% | 21:41-55 (empty arenas) |
| ATS skid 4+ (back) | close | 1,741-1,582 · 52.4% | +0.0% | 0.50 | 6/10 | 2023, 26-27: 1,021 · 51.6% · −1.4% | |
| ATS skid 4+ as a dog | close | 948-814 · 53.8% | +2.6% | 0.12 | **8/9** | 2023, 26-27: 589 · 51.6% · −1.6% | 17:78-55 ... 23:142-141 26:122-108 27:40-36 |
| ATS contrarian \|d_cover_avg\| ≥ 3.7 | close | 7,439-6,823 · 52.2% | −0.4% | 0.71 | 5/10 | 2026-27: 2,552 · 53.2% · +1.6% | |
| Wild blend (close) | close | 2,970-2,586 · 53.5% | +2.0% | 0.06 | 8/10 | 2026-27: 968 · 51.0% · −2.6% | in-sample seasons carry it |
| Neutral-site fav at the DK open → dog | open | 326-266 · 55.1% | +4.7% | 0.10 | 3/3 | 2027a: 245 · 56.3% · +6.9% | 26b:4-1 26c:184-158 27a:138-107 |
| **Dog of 10+ at the DK open** | open | **649-529 · 55.1%** | **+5.1%** | **0.033** | **3/3** | 2027a: 510 · 54.3% · +3.6% | 26b:311-244 26c:61-52 27a:277-233 · CLV +0.31 |
| Model total side, DK shade −112+, gap 3 (open) | open | 97-71 · 57.7% | +8.1% | 0.09 | 2/2 | 142 · 56.3% · +5.5% | CLV +1.05 |
| Model under at the open, gap 3+ | open | 151-133 · 53.2% | +1.4% | 0.42 | 2/2 | 237 · 53.2% · +1.4% | CLV +0.76 |
| Lopsided opening juice | open | 87-65 · 57.2% | +3.9% | 0.13 | 1/2 | 110 · 60.0% · +8.8% | |
| Model spread side, DK shade −115+ (close) | close | 91-63 · 59.1% | +9.7% | 0.06 | 1/1 | 2027 only, seen before written | |
| ATS contrarian at the open | open | 1,011-869 · 53.8% | +2.6% | 0.12 | 2/3 | 722 · 53.0% · +1.1% | 2027 road tilt |
| Wild blend at the open (refit) | open | 366-246 · 59.8% | +14.1% | 0.000 | 3/3 | 2027a: 390 · 57.4% | 26b-26c are the blend's own fit season |
| Road cover rate ≤ .381 at the open | open | 540-407 · 57.0% | +9.0% | 0.002 | 2/3 | 383 · 58.0% | 26b-26c in-sample |
| #12 model side at the close, gap 3+ | close | 2,353-2,389 · 49.6% | −5.1% | 1.00 | 2/10 | | the model loses at the close |
| #12 model side at the open, gap 3+ | open | 312-329 · 48.7% | −7.7% | 0.97 | 0/3 | | CLV +0.65 that never pays |

The opening-line scan rows (road cover rate, wild blend, 3PA gap, assist rate, FT × technicals,
road form slump, road over × homestand) look strong over "all units", but their 2026 blocks are the
season their thresholds and weights were fit on, and their 2027 block is the season the board used
to pick them. Re-fit walk-forward, the 2026 Jan-Apr blocks (still their own fit season) went 48.6-51.4% for
five of the six non-blend rows; FT% × technicals went 258-199 (56.5%).
**They have no evidence that isn't selection** (agreeing with the shadow-book write-up), and the
re-derived scan in section 1 is the forward-honest version of them: 51.5% / 50.0%.

The closing-line conference rows do have a real out-of-sample window (2026-27 were never used to
define them) but were *kept* on the board because of it, and the F1 union shows the method that
found them doesn't work forward. Only three rows pass the survival bar on "all units": NEC road
under, MAAC conference under (fails the 2027 condition, 6-7), and Summit home over. Their pre-2026
units are in the definition window, so "survives" there is not evidence.

### 3. The seven pre-registered families

All units are out of sample for these (defined here before running). Survivors marked **bold**.

| Family | Best variant, walk-forward | Verdict |
|---|---|---|
| F1 low-attention conference totals | union 50.8% (9,749), −288u; model total side in low-attention games, gap 3+: 49.6% (4,660), 0/7 seasons; power-league games 50.2% | dead. Mechanism: MAAC and NEC conference games have low totals (138-139) and NEC the lowest FT rate; Summit has the highest totals (148) and lines already *above* the teams' scoring averages, yet it goes over; the model's total is within 0.4 of the line in all of them, so the model doesn't see it either. The market is not less efficient in low-attention totals by our model's measure. |
| F2 stale DK opener, low liquidity | model spread side at the open, gap 3+, both teams outside our top 100: 54.4% (206); one top-100 team: 51.8% (282). Totals: 51.9% / 53.0% | dead. Low-liquidity opens are *not* staler: the line moves toward our model by 16% of the gap (±2%) in low games vs 19% (±4%) with a top-50 team, and |move| is smaller (1.00 vs 1.30 pts). The model gap doesn't predict the result vs the open in either group (slope −0.05 ±0.19, +0.09 ±0.28). |
| F3 early-season prior lag | back the side whose rating rose 6+ above its prior, Nov-Dec, close: 48.6% (3,680), **0 of 9 seasons** above BE; at the open 48.7% (536); walk-forward tail/side 52.0% (1,657) | dead, and the wrong way: the market doesn't lag our rating updates; the riser is, if anything, slightly overpriced. |
| F4 3PT / FT / TO / record luck | fade the luckier defense (\|d_luck_pts_d\| ≥ 3): 52.1% (10,739), 3/10; opponent 3P% luck, FT luck, 3P% offense, hot shooting, Pythagorean luck, close wins, forced TOs: 49.7-52.1%; totals (both defenses lucky): 49.7-50.6% | dead. Shooting luck is priced. |
| F5 big home dogs | k and side walk-forward: 52.6% (711); fixed 12+: 54.6% (603), 6/8 seasons, p 0.15 | keep watching only (the board row); the walk-forward choice of k wanders and loses. |
| F6 totals after extreme pace | both teams' last game 6+ possessions above their own pace: **walk-forward chose the OVER every season** (pre-registered: under): 77-51, 60.2%, +14.6%, 4/4 seasons, p 0.047; same rule all seasons 172-144 (54.4%, 316); at 4+ possessions 53.3% (831), 5+ 53.7% (512), 8+ 49.2% (122). Last game 15+ over → under: 50.1% (921) | technically meets the bar, but 128 test bets, the wrong direction from the hypothesis, and it fades at nearby thresholds: **noise until shown otherwise** (under 300). Watch. |
| F7 last-5 vs season form | every variant 49.9-50.2% at the close, 50.4-52.2% at the open | dead. |

### 4. Portfolios

**Walk-forward union** (each unit: every rule whose own earlier walk-forward record beat 52.38%
on 50+ bets; ≤ 3 bets per rule per day; one bet per game; conflicts skip):

| Union | Record | ROI | Units | Max DD | Bets/wk | Clean units |
|---|---|---|---|---|---|---|
| spread, close | 3,496-3,214 · 52.1% | −0.5% | −35.2 | 137.4 | 43 | 2026-27: 541-457 · 54.2% |
| total, close | 958-803 · 54.4% | +3.8% | +66.9 | 29.4 | 19 | 2026-27: 408-328 · 55.4% (but it is the conference rows) |
| spread, open | 226-177 · 56.1% | +7.0% | +28.2 | 11.7 | 31 | 2027a 147-110, carried by board rows chosen on 2027 |
| total, open | 177-168 · 51.3% | −2.1% | −7.2 | 23.5 | 29 | |

**L2 logistic stack** of every fixed rule's signal (λ = 50, bet at p ≥ 0.55, fit walk-forward):
spread close 172-172 (50.0%, −4.5%); total close 164-160 (50.6%); spread open 96-83 (53.6%, +1.8%,
CLV +0.65); total open 34-23 (59.6%, 57 bets). The stack finds nothing the rules don't, and at the
close it loses.

**Fixed portfolio of the shadow-book candidates** (one bet per game and market, first rule wins),
DraftKings prices, both seasons. Rules: neutral-site Nov-Dec dog at the open, model under at the open
(gap 3+), model total side DK already shades (−112+, gap 3+), dog of 10+ at the open.

| Portfolio | Season | Record | ROI | Units | Max DD | Bets/wk | CLV (pts) |
|---|---|---|---|---|---|---|---|
| A: shadow candidates + dk-dog-10 | 2026 | 1,055-906 · 53.8% | +2.5% | +49.0 | 28.4 | 109 | +0.17 |
| | 2027 (Nov-Dec) | 566-476 · 54.3% | +3.4% | +35.1 | 26.8 | 174 | +0.67 |
| | both | 1,621-1,382 · 54.0% | +2.8% | +84.2 | 29.2 | 125 | +0.34 |
| B: A + MAAC conf under, NEC road under, home dog 12+, Big South home over | both | 1,847-1,522 · 54.8% | +4.4% | +149.8 | 28.8 | 140 | |

By rule in A: dk-dog-10-open 2026 596-529 (+11.3u) / 2027 260-221 (+15.1u); model-under-open-3
253-213 (+17.2u) / 126-111 (+3.4u); neutral-dog-open 104-81 (+13.9u) / 138-107 (+17.0u);
shade-agree-total-open 102-83 (+6.5u) / 42-37 (−0.4u). Portfolio A's 2026 is explore for every rule
in it and its 2027 is the one holdout the strategy study already looked at, so this table is a
summary of known numbers, not a new test. Its value is the shape: about +3% at real prices, a
30-unit drawdown, positive CLV in both seasons. B's extra +66u is the board's conference rows on
their selection years.

## Verdict

**Dead as an edge search; the shadow book is the right instrument and its candidate list is right.**
Re-chosen honestly each season, no family, no re-derived scan and no stack beats −110 in any market
at either line. The seven mechanism families are dead (F3 prior lag is consistently *wrong*-way;
F1/F2 show the market is not less efficient in low-attention games by our model's yardstick), except
F6's pace-spike over, which is 128 bets of noise until forward data says otherwise. What remains is
the opening-line group the strategy study found: it is positive in every test block, positive CLV,
and the only one with a mechanism the data supports (DraftKings' openers lean toward favorites and
the line moves to the dog). It is +3% at real prices, not a bankroll.

### Ranked candidates for the shadow book (specs in `quant/betting/shadow.py`'s Rule format)

`g` is shadow.py's `view()`. "Entry" is shadow.py's entry point. Every input is known at entry.

1. **dk-dog-10-open: raise to `candidate`.** Walk-forward 649-529 (55.1%), +5.1%, p 0.033, 3/3
   blocks, CLV +0.31; 2027 54.3% (510). Largest sample, positive CLV, a mechanism (DK opens shade
   to favorites; the move goes to the dog). Caveat: "10+" was described from both seasons.
```json
{"id": "dk-dog-10-open", "name": "Underdog of 10+ at the DraftKings opener", "market": "spread", "entry": "open",
 "pick": "dog(g) if abs(g['line']['home_spread']) >= 10 else None",
 "source": "lab/findings/2026-12-19-edge-portfolio.md", "explore": "2026", "status": "candidate",
 "evidence": {"walk_forward": "649-529, 55.1%, ROI +5.1%, p 0.033, 3/3 blocks", "clv": 0.31}}
```
2. **neutral-dog-open: keep `candidate`.** 326-266 (55.1%), +4.7%, 3/3 blocks; 2027 56.3% (245).
   Spec unchanged (already in shadow.py: Nov-Dec, neutral, DK opening dog, skip if moved 1.5+ to
   the dog).
3. **shade-agree-total-open: keep `candidate`.** 97-71 (57.7%), +8.1%, 2/2 blocks, CLV +1.05; thin
   (168). Spec unchanged.
4. **model-under-open-3: keep `candidate`, weakest of the four.** 151-133 (53.2%), +1.4%, CLV +0.76.
   Spec unchanged.
5. **pace-spike-over: new, `watch`.** Pre-registered as an under; walk-forward picked the over in
   every season. 128 test bets: noise until 200+ forward bets. Needs one new context field.
```json
{"id": "pace-spike-over", "name": "Both teams' last game 6+ possessions above their own average pace: over",
 "market": "total", "entry": "pregame",
 "pick": "'over' if g['h']['last_pace_dev'] >= 6 and g['a']['last_pace_dev'] >= 6 else None",
 "needs": "Teams.context(): last_pace_dev = possessions of the team's last game minus the mean of its earlier games' possessions (needs 4+ games); possessions per game = mean of both sides' fga - orb + to + 0.475*fta (shadow.py _poss)",
 "source": "lab/findings/2026-12-19-edge-portfolio.md", "explore": "2018-2027 (walk-forward)", "status": "watch",
 "evidence": {"walk_forward": "77-51, 60.2%, 4/4 seasons, p 0.047", "all_seasons": "172-144, 54.4%"}}
```
6. **conf-totals-dk: new, `watch` (post-hoc).** The F1 union lost on consensus closes 2019-23
   (−354u) but won at DraftKings' closes: 2026 878-751 (53.9%, +48.5u), 2027 273-230 (54.3%,
   +18.6u). That split was noticed after the run, so it is a hypothesis about DraftKings' totals,
   not evidence. Frozen rule set = the levels the walk-forward chose for 2027 (trained through 2026).
```json
{"id": "conf-totals-dk", "name": "Conference totals table (walk-forward set for 2027): net vote of the levels below",
 "market": "total", "entry": "pregame",
 "pick": "vote = sum(+1 for over-levels matched, -1 for under-levels matched); 'over' if vote > 0, 'under' if vote < 0, else None",
 "levels": {"conf_game (h_conf == a_conf)": {"over": ["ACC", "BSky", "Horz", "Slnd", "Sum"], "under": ["Metro", "NEC", "SWAC"]},
            "h_conf": {"over": ["BSky", "BSth", "CAA", "Slnd", "Sum"], "under": ["Metro", "NEC"]},
            "a_conf": {"over": ["ASun", "BSky", "Pat", "Slnd", "Sum"], "under": ["Metro", "NEC", "SWAC"]}},
 "source": "lab/findings/2026-12-19-edge-portfolio.md", "explore": "2019-2026", "status": "watch"}
```
7. **Keep as `watch`, no change:** home-dog-12, nec-road-under, maac-conf-under (2027 6-7),
   bigsouth-home-over, ivy-road-away: real out-of-sample windows, but board-selected on them and
   each under 200 bets. **Demote or retire:** ats-skid-dog (out of sample 2023, 2026-27: 51.6%,
   589 bets, −1.6%), and the opening-line scan rows (ats-contrarian, road-form-slump,
   road-over-homestand, tpr-gap-under, ppg-tpr-under, road-assist-under, ft-tech-under,
   wild-blend-open): every bit of their evidence is their own fit season or the season that picked
   them. Keep them in the shadow book only because forward data is free.

Not added to `quant/research/outliers.json`: nothing new clears the bar with a clean holdout. The
dk-dog-10-open row's note now carries the walk-forward result.

**What would change this:** 200+ forward shadow bets per candidate (Jan-Mar 2027 for the totals,
next November for the neutral-site dog). If portfolio A holds +2-3% with positive CLV on ~1,000
forward bets, that is a real if small edge (1,000 bets at a true 54% is still under break-even 7%
of the time).

**Hand-off:** none to Model or Betting settings. For the Betting desk (lead to file as `div:betting`
+ `handoff`): raise `dk-dog-10-open` to candidate; add `pace-spike-over` and `conf-totals-dk` as watch
rules (the first needs `last_pace_dev` in `Teams.context`); demote the opening-line scan rows'
evidence to "forward only" on the dashboard.
