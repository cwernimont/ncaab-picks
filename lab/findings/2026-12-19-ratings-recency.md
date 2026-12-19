# Ratings: separate recency for efficiency and tempo, and the data-only 2027 prior (issue #26)

**Hypothesis:** the model review found no recency weighting best for margins and a short curve
best for totals, so AdjO/AdjD and tempo might each want their own curve. Separately, a 2027
prior built from 2026's data-only final (no prior of its own) should beat the chained one.

**Data:** game log 2016-2027; explore 2016-2025 (46,823 games), holdout 2026-27 (6,464 games,
2027 to 2026-12-18). Every game day rated from earlier games only (`lab.studies.model_daily`),
raw projections (`quant.model.project`, no slate calibration), games from day 15 of each season.
For every pair of curves each season's prior is rebuilt the way `quant prior` now does it
(data-only final of the season before, under the same curves). `RECENCY` drives AdjO/AdjD,
the new `RECENCY_TEMPO` drives tempo. Script: `python -m lab.studies.ratings_recency`.

**Result.** Margin / total MAE (points):

| AdjO/AdjD recency | tempo recency | explore | holdout |
|---|---|---|---|
| **(40, 80, .6) (current)** | **(40, 80, .6) (current)** | **8.841 / 13.290** | **9.238 / 13.602** |
| (40, 80, .6) | none | 8.842 / 13.300 | 9.239 / 13.620 |
| (40, 80, .6) | (20, 60, .5) | 8.841 / 13.289 | 9.238 / 13.605 |
| (40, 80, .6) | (14, 42, .5) | 8.841 / 13.294 | 9.239 / 13.617 |
| (40, 80, .6) | (10, 30, .3) | 8.842 / 13.321 | 9.239 / 13.656 |
| none | (40, 80, .6) | 8.844 / 13.304 | 9.243 / 13.603 |
| none | none | 8.844 / 13.313 | 9.243 / 13.620 |
| none | (20, 60, .5) | 8.844 / 13.303 | 9.242 / 13.607 |
| none | (14, 42, .5) | 8.844 / 13.308 | 9.243 / 13.619 |
| none | (10, 30, .3) | 8.844 / 13.335 | 9.243 / 13.658 |

The best explore setting, (20, 60, .5) for tempo, beats the current curve by 0.001 points of
total MAE, which is noise; on the holdout it is 0.003 worse. Dropping recency for efficiency is
worse on both splits (+0.003 explore, +0.005 holdout), the opposite of the model review's
reading. That review rated with chained priors and the old solver; with data-only priors
and the converged solver the current curve is best for margins too. Shorter tempo curves hurt
totals steadily.

**2027 prior** (2027 to date, raw projections, margin / total MAE):

| Prior | from day 1 (1,952 games) | after two weeks (1,350) |
|---|---|---|
| committed (chained: 2026's final included 2026's own prior) | 10.010 / 13.611 | 9.771 / 13.613 |
| **data-only** (`rt.compute(rows, end, {})`, now what `quant prior` builds) | **9.989 / 13.602** | **9.763 / 13.599** |

Not worse, slightly better on both, and less compressed (AdjEM spread SD 10.55 vs 10.34). The
committed 2027 prior is rebuilt that way; the mean team moves 0.77 points of AdjEM.

**Verdict:** recency: dead, keep `RECENCY = RECENCY_TEMPO = (40, 80, 0.6)`. The split stays in
the code so the next test is one setting away. Prior: promoted (data-only build, 2027 rebuilt).

**Hand-off:** none; issue #26.
