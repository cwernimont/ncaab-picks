# Shadow book: paper-trading every lead, and the replay that seeds it

**Hypothesis:** of the leads R&D published on 2026-12-18 (issue #25 and its comments, plus every
HOLDS / THIN row of the Research tab's outlier board), some are real. The only test the market
can't have leaked into is forward results, so each lead becomes a declared rule that posts a 1u
paper pick at DraftKings' actual price every run, even while real picks are paused, and is graded
on CLV and on results. Issue #5 asked for a "line moved hard against us" guard: every paper pick
records the move and whether the guard would have vetoed it, so it is measured per rule rather
than switched on blind.

**Data:** replay over the 2026 season and 2027 through 2026-12-17, through the live code path
(`quant/betting/shadow.py`: same team context, rule predicates and grading as the pipeline) on
`strategy_replay`'s cleaned lines (flipped DraftKings opens blanked, suspect closes dropped; first
two weeks of each season skipped, as the strategy replay does). Entry points in the replay: open =
DraftKings' open; pregame and close = the close (the game log keeps no pregame line), so
close-entry rules have no CLV. Team context checked against `lab/features.py` on all 1,334 2027
games: identical. `python -m lab.studies.shadow_replay [--publish]`; stats in
`quant/betting/shadow_replay.json`.

## Replay, per rule

Cells: bets · win · ROI per unit at DraftKings' prices. "Holdout" = the replay seasons after the
ones the rule was found on (2027 for 2026 rules, 2026-27 for 2015-23 rules). Last column: the #5
guard (spreads: moved 2+ against us since the open; totals 3+), ROI of the bets it keeps / vetoes,
over both seasons.

| rule | entry | found on | 2026 | 2027 | holdout | holdout CLV (95%) | #5 kept / vetoed ROI |
|---|---|---|---|---|---|---|---|
| `neutral-dog-open` | open | 2026 | 184 · 57.1% · +9.2% | 249 · 56.2% · +6.7% | 249 · 56.2% · +6.7% | +0.53 [+0.29, +0.77] | - |
| `ats-skid-dog` | pregame | 2015-2022 | 223 · 52.0% · -1.0% | 78 · 52.6% · +0.1% | 301 · 52.2% · -0.7% | n/a (bets the close) | -4.6% (266) / +29.2% (35) |
| `lopsided-open-juice` | open | 2026 | 268 · 52.6% · -4.2% | 109 · 57.8% · +4.8% | 109 · 57.8% · +4.8% | +0.47 [+0.07, +0.87] | - |
| `model-under-open-3` | open | 2026 | 468 · 54.7% · +4.5% | 239 · 53.6% · +2.1% | 239 · 53.6% · +2.1% | +0.69 [+0.36, +1.01] | - |
| `shade-agree-spread` | close | 2026 | 534 · 53.2% · -1.4% | 161 · 60.2% · +11.8% | 161 · 60.2% · +11.8% | n/a (bets the close) | +5.6% (434) / -4.9% (261) |
| `shade-agree-total-open` | open | 2026 | 338 · 55.0% · +3.3% | 147 · 57.1% · +7.0% | 147 · 57.1% · +7.0% | +1.16 [+0.74, +1.59] | - |
| `dk-dog-10-open` | open | 2026 | 1139 · 53.5% · +1.9% | 508 · 53.9% · +2.9% | 508 · 53.9% · +2.9% | +0.66 [+0.51, +0.82] | - |
| `ats-contrarian` | open | 2026 | 917 · 54.0% · +3.1% | 363 · 57.6% · +10.1% | 363 · 57.6% · +10.1% | +0.28 [+0.10, +0.46] | - |
| `home-dog-12` | close | 2015-2023 | 96 · 58.3% · +11.1% | 10 · 60.0% · +15.3% | 106 · 58.5% · +11.5% | n/a (bets the close) | +13.0% (81) / +6.6% (25) |
| `maac-conf-under` | close | 2015-2023 | 139 · 65.5% · +25.1% | 13 · 46.2% · -11.6% | 152 · 63.8% · +21.9% | n/a (bets the close) | +25.0% (121) / +10.2% (31) |
| `maac-road-under` | close | 2015-2023 | 175 · 61.7% · +17.9% | 58 · 41.4% · -20.9% | 233 · 56.7% · +8.2% | n/a (bets the close) | +11.3% (189) / -5.0% (44) |
| `maac-home-under` | close | 2015-2023 | 157 · 66.2% · +26.6% | 40 · 55.0% · +4.9% | 197 · 64.0% · +22.1% | n/a (bets the close) | +25.1% (159) / +9.8% (38) |
| `nec-road-under` | close | 2015-2023 | 117 · 58.1% · +11.1% | 41 · 63.4% · +20.6% | 158 · 59.5% · +13.6% | n/a (bets the close) | +17.3% (140) / -15.1% (18) |
| `nec-home-under` | close | 2015-2023 | 88 · 58.0% · +11.0% | 22 · 27.3% · -48.3% | 110 · 51.8% · -0.9% | n/a (bets the close) | -1.4% (97) / +2.7% (13) |
| `summit-home-over` | close | 2015-2023 | 101 · 47.5% · -9.0% | 27 · 77.8% · +48.1% | 128 · 53.9% · +3.1% | n/a (bets the close) | +1.0% (108) / +14.4% (20) |
| `bigsouth-home-over` | close | 2015-2023 | 107 · 59.8% · +14.2% | 27 · 66.7% · +27.4% | 134 · 61.2% · +16.8% | n/a (bets the close) | +22.1% (122) / -36.4% (12) |
| `ivy-road-away` | close | 2015-2023 | 92 · 57.6% · +10.6% | 35 · 54.3% · +4.1% | 127 · 56.7% · +8.8% | n/a (bets the close) | +11.5% (112) / -11.6% (15) |
| `road-form-slump` | open | 2026 | 929 · 52.4% · +0.1% | 108 · 59.3% · +13.6% | 108 · 59.3% · +13.6% | +0.37 [+0.06, +0.68] | - |
| `road-over-homestand` | open | 2026 | 896 · 53.1% · +1.5% | 274 · 58.8% · +12.5% | 274 · 58.8% · +12.5% | +0.51 [+0.31, +0.72] | - |
| `tpr-gap-under` | open | 2026 | 943 · 52.7% · +0.7% | 250 · 57.2% · +9.1% | 250 · 57.2% · +9.1% | -0.06 [-0.38, +0.26] | - |
| `ppg-tpr-under` | open | 2026 | 938 · 53.1% · +1.5% | 255 · 56.5% · +7.9% | 255 · 56.5% · +7.9% | +0.05 [-0.25, +0.34] | - |
| `road-assist-under` | open | 2026 | 924 · 53.0% · +1.3% | 331 · 56.8% · +8.4% | 331 · 56.8% · +8.4% | +0.12 [-0.15, +0.40] | - |
| `ft-tech-under` | open | 2026 | 936 · 53.7% · +2.8% | 337 · 56.1% · +7.1% | 337 · 56.1% · +7.1% | +0.14 [-0.13, +0.41] | - |
| `wild-blend-open` | open | 2026 | 919 · 56.3% · +7.5% | 366 · 56.8% · +8.3% | 366 · 56.8% · +8.3% | +0.35 [+0.16, +0.54] | - |

Not seeded: the two wild blends the board marks FADES; the residual model's strong calls (a ridge
fit over ~400 numpy features; not portable to the standard-library live path, see hand-offs).

## How to read it (the honest part)

1. **Most 2026-found "open" rules have no clean holdout.** The scan rules (`ats-contrarian`,
   `road-form-slump`, `road-over-homestand`, `tpr-gap-under`, `ppg-tpr-under`, `road-assist-under`,
   `ft-tech-under`, `wild-blend-open`) reached the board *because* they held on 2027, and the board's
   own noise check says as much: 84 of 248 open-spread outliers and 48 of 299 open-total outliers
   held, against 91 and 58.5 expected from no-skill rules. Their 2027 column is selection, not
   evidence. 2027 also has a tailwind for road sides (away covers 53.0% at the open vs 50.7% in
   2026), which flatters every "back the road team" rule. Their explore ROIs are +0.1% to +3.1%,
   except the wild blend (+7.5%, best of 4,000 draws, so overfit by construction). Forward only.
2. **Clean holdouts** (rule found on 2026, tested once on 2027 in the write-up that proposed it):
   `neutral-dog-open`, `model-under-open-3`, `shade-agree-total-open`. All three keep a positive ROI
   in both seasons *and* a CLV interval above zero on the holdout (+0.53, +0.69, +1.16 points).
   That combination is what a real edge looks like. They are declared `candidate`.
3. **`dk-dog-10-open`** has the biggest sample (1,647 bets, +2.2%, holdout CLV +0.66 [+0.51, +0.82]),
   but it was described from both seasons at once, so its holdout isn't clean. Strong watch.
4. **Conference totals and big home dogs** were found on 2015-23 and both 2026 and 2027 are
   genuine holdout: `maac-home-under` 64.0% (197), `maac-conf-under` 63.8% (152), `nec-road-under`
   59.5% (158), `bigsouth-home-over` 61.2% (134), `home-dog-12` 58.5% (106), `ivy-road-away` 56.7%
   (127). They bet the close, so there is no CLV to back them and each is under 200 bets; the
   closing-total scan held 12 rules vs 7.5 expected, a modest excess. Overlapping (the three MAAC
   rules share most games). Watch; ROI bar below.
5. **Fading / dead in this replay:** `ats-skid-dog` (−0.7% on 301 holdout bets; the earlier 54.5%
   didn't reproduce on cleaned lines), `nec-home-under` (−0.9%; 6-16 in 2027), `summit-home-over`
   (−9.0% in 2026), `lopsided-open-juice` (−4.2% on 2026, its explore season, on cleaned lines),
   `shade-agree-spread` (−1.4% on 2026 explore; the 2027 +11.8% was seen before the rule was
   written). Kept in the shadow book because forward data is cheap, but they are not leads.

## Issue #5: the "moved hard against us" guard

Pooled over the close-entry rules: spreads moved 2+ against the side went −0.8% (336) vs +4.0%
kept (893); totals moved 3+ against went +0.5% (176) vs +15.2% kept (936). It helps
`shade-agree-spread` (vetoed −4.9% vs kept +5.6%), `maac-road-under`, `nec-road-under`,
`bigsouth-home-over`, `ivy-road-away`; it hurts `ats-skid-dog` (vetoed 24-11), `summit-home-over`
and `nec-home-under`. On the desk's own model side at the close (no other filter), the guard is
mixed: spreads, gap 2+, vetoed −2.2% (660) vs kept −4.7% (1,545), so it doesn't help; totals, gap
3+, vetoed −8.9% (965) vs kept −2.4% (1,262), so it does. Thresholds were set before the replay
was run (2.0 / 3.0; moves are whole points in this data, so 1.5 and 2.0 are the same rule) and not
tuned after. **Verdict:** keep it as a flag, not a filter. Every paper pick records `move` and
`vetoed`, and `report()` shows each rule with and without its vetoed picks (`live_kept`).
Open-entry rules can only be vetoed live, when our first look comes after the book's open. None
of the four real picks of 2026-12-18 would have been vetoed (moves 1.0, 0, −2.0, 0).

## Promotion criteria (watch → candidate → live)

Forward shadow bets only; the replay's holdouts have been looked at and can't promote anything.

- **watch:** every rule starts here.
- **candidate:** either (a) the replay bar: positive ROI on its explore seasons, plus a clean
  holdout with ROI > 0 and a CLV 95% interval above 0 on 100+ bets; or (b) forward: CLV 95% interval
  above 0 on 60+ shadow bets, or ROI > 0 on 200+ shadow bets at real prices. `report()` computes
  (b) every run (`bar.clv`, `bar.roi`; `SHADOW_PROMOTE` in config).
- **live:** ROI > 0 on 200+ forward shadow bets at real prices **and** the CLV interval above 0
  (waived for close-entry rules, where CLV is 0 by construction); `bar.ready` in `report()`. Then a
  PR that cites this file and the shadow numbers, flat 1u, and a cap on how many rules can fire on
  one game (several rules overlap). A human merges it.
- **back to watch / retired:** forward CLV mean below 0 after 100 bets, or ROI below −10% after 200.

Pace: on the 2026-12-18 slate the book would have posted 76 paper picks across 13 rules (3 for
`model-under-open-3`, 4 for `shade-agree-total-open`, 5 for `neutral-dog-open`). The two totals
candidates reach 60 CLV bets in two to three weeks and 200 graded bets around February.
`neutral-dog-open` is Nov-Dec only, so it gets two more weeks this season and its 200 next
November; March 2027 neutral sites (the second holdout #25 asked for) are worth a separate
March rule if the lab wants one.

**Verdict:** keep watching, with three candidates (`neutral-dog-open`, `model-under-open-3`,
`shade-agree-total-open`) and `dk-dog-10-open` close behind. Nothing is ready for real money yet.

**Hand-off:** none opened here. Suggested for the lead: `div:site` to render `site/data/shadow.json`
(`quant.betting.shadow.report()`, shape in docs/CONTRACTS.md); `div:model` to publish the residual
model's coefficients as a standard-library scorer if its strong calls are to join the shadow book.

## Update, 2026-12-19: edge projection, new rules, evidence flag

The replay now runs model rules on the live edge projection, fit walk-forward, with the efficiency
model kept under `base` in `shadow_replay.json`. `model-under-open-3` goes from +2.1% to +9.7% on
its 2027 holdout and `shade-agree-total-open` from +7.0% to +10.9%; CLV roughly doubles. New
candidates: `edge-spread-open`, `edge-total-open` (true open only) and `dk-dog-10-open` (R&D
walk-forward). New watch rules: `edge-*-first`, `pace-spike-over`, `conf-totals-dk`,
`rubric-no-shoot-disagree`, `conf-tourney-under-both-b2b`. The opening-line scan rows and
`ats-skid-dog` are marked `evidence: "forward-only"`. Entry timing, the portfolio and the
details are in [2026-12-19-edge-rules.md](2026-12-19-edge-rules.md).
