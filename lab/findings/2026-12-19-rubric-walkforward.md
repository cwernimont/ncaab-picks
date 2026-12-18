# Rubric weights, walk-forward on 11 seasons (#8)

Follows [2026-12-18-defense-rubric.md](2026-12-18-defense-rubric.md), which checked one preset
on 2027 through Dec 17 (85 holdout games).

**Hypothesis** (`lab/IDEAS.md`, 2026-12-19): lines anchor on power ratings (AdjEM). A Rubric blend
of four-factor percentiles ranks teams differently. When the two disagree, backing the rubric's
team may cover if the weighting is one that tracked covers in earlier seasons.

**Data:** 2015-2023 consensus closes, graded at -110 and skipping pre-2026 neutral-site games
(`spots.spread_ok`). The holdout is 2026-2027 DraftKings closes at real prices, 2027 through
Dec 17. Profiles come from each morning's own ratings (`lab/studies/model_daily.py` cache, current
settings) plus season-to-date four factors, SOS and WAB, recomputed exactly as `ratings.compute`
does. On 2026-01-15 every factor and the rank match to the solver tolerance (`--check`). Both
teams need 5+ games, which was fixed before any run. Gradable games per season run 2,499-4,655,
and 954 in 2027. Run `python -m lab.studies.rubric_grid`, about 75 s. The output is in
`lab/out/rubric_grid.txt`.

**Method:** 873 weightings. Each of the 4 categories (offense, defense, shooting detail, résumé)
gets a weight of 0-3. The offense and defense four factors use one of 4 inner sets: Oliver
40/25/20/15, eFG only, equal, or no eFG (0/40/30/30). For season S the procedure picks the
weighting with the best cover rate on all lined seasons before S, with at least 400 games, and
grades it on S. Each year 2017-2023 is a true out-of-sample read of the procedure. 2026 and 2027
are the holdout, each graded once with the weighting picked before it.

## Results

**Presets (fixed, no search), back the rubric's team on disagreement:**

| Preset | 2015-2023 | 2026-27 DK | ROI | DK open→close toward pick |
|---|---|---|---|---|
| Four factors (default) | 2,280-2,276 50.0% | 416-410 50.4% | -3.8% | -0.07 |
| Defense first (55/45) | 2,323-2,325 50.0% | 443-428 50.9% | -2.9% | -0.06 |
| March résumé | 1,787-1,803 49.8% | 357-347 50.7% | -3.3% | -0.02 |

The defense-first preset is dead. Its 54% in the 12-18 write-up was 85 games.

**Walk-forward pick per season:**

| Season | Chosen on earlier seasons | Train | Result |
|---|---|---|---|
| 2017 | O1 D0 S0 R2, no-eFG | 53.0% (1,053) | 288-277 51.0% |
| 2018 | same | 52.3% (1,618) | 322-301 51.7% |
| 2019 | O1 D3, no-eFG | 52.6% (3,427) | 573-565 50.4% |
| 2020 | same | 52.1% (4,565) | 589-617 48.8% |
| 2021 | **O2 D3, no-eFG** | 51.6% (5,481) | 391-377 50.9% |
| 2022 | same | 51.5% | 560-491 53.3% |
| 2023 | same | 51.8% | 584-549 51.5% |
| **Explore total 2017-2023** | | | **3,307-3,177 51.0%**, -2.6% at -110, p=0.05 |
| 2026 | O2 D3, no-eFG | 51.7% (8,433) | 718-640 52.9%, +1.0% |
| 2027 | same | 51.9% (9,791) | 140-109 56.2%, +7.4% |
| **Holdout 2026-27** | | | **858-749 53.4% (n=1,607), +2.0% ROI at DK prices, p=0.003** |

The weighting the procedure settled on: offense 40%, defense 60%, and inside each one only
turnovers, offensive rebounding and FT rate (40/30/30), with no eFG%. No shooting detail and no
résumé. By season it was 52.9, 52.6, 51.4, 52.9, 50.3, 50.5, 50.9, 53.3, 51.5, 52.9 and 56.2%:
**above 50% in all 11 seasons**. It beat break-even in only 5 of them.

- **Line movement:** none toward the pick. DraftKings open→close was +0.06 pts in 2026 (n=1,358)
  and -0.02 in 2027 (n=249). If the edge is real it lives at the close, and the market does not
  learn it during the day.
- **By time of season:** 2015-2023 went 54.0% (1,173) in the first 40 game days and 51.4% (7,260)
  after. 2026-27 went 51.8% (367) early and 53.9% (1,240) later. The two eras disagree, so there is
  no timing rule.
- **Noise check:** across all 873 weightings the 2015-2023 cover rate runs 48.1% to 51.7%, median
  49.6%. Disagreeing with the power rank usually loses, which is what an efficient line predicts.
  The rank correlation between a weighting's 2015-2023 rate and its 2026-27 rate is **+0.51**, so
  the grid's ordering carries over and is not pure luck. The eFG-only rubrics went the other way:
  O1 D1 eFG-only went 48.6% and 49.5% in 2026-27, and offense-eFG only went 47.9% and 47.8%.
- **Why it might exist:** eFG% is the noisiest four factor, with 3-point shooting the most
  luck-driven part of it, and AdjEM absorbs it in full. A team whose turnovers, boards and free
  throws rank it above its efficiency rank has probably shot below its true level. Ratings and the
  line, which is anchored on ratings, then underrate it. This is the same luck-regression story as
  the 3P/FT-luck ideas in the outlier hunt, reached from a different direction.

## Verdict

**Positive outlier, keep watching. Not a standalone bet.** It passes the protocol bar on size: the
holdout has 1,607 games, it held, and it has a reason to exist. It fails on strength. The walk-forward
explore read is only 51.0%, the edge is about one point of cover rate (53.4% against 52.4% break-even
at real prices), and there is no CLV. At -110 the expected ROI is roughly +1-2%, inside the noise of
one season. It is on the outlier board (`strat-rubric-no-shoot-disagree`, HOLDS).

**Suggested use:** have div:betting paper-trade it in the shadow book at the close for the rest of
2027, and test it as a tiebreaker or a +0.5-pt nudge stacked with another lead, such as the ATS-skid
dog. The weights must stay frozen: any re-tune needs a new holdout.

**Can #8 close?** Yes. The question was whether games where the rubric disagrees with the power rank
go the rubric's way. The answer is no for the presets, and a small yes for a weighting chosen
walk-forward, with the numbers above. The follow-up is a div:betting paper-trade issue, not more lab
work.

**Hand-off:** none opened from the lab (the lead files issues). Weights for the paper-trade, in the
Rubric export shape:
`{"version": 1, "cats": [{"weight": 50, "factors": {"efg_o": 0, "to_o": 40, "orb_o": 30, "ftr_o": 30}},
{"weight": 75, "factors": {"efg_d": 0, "to_d": 40, "orb_d": 30, "ftr_d": 30}}, {"weight": 0, "factors": {}},
{"weight": 0, "factors": {}}]}`
