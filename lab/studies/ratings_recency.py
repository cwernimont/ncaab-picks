"""Separate recency curves for efficiency (AdjO/AdjD) and tempo, and the data-only 2027 prior.

The model review (lab/findings/2026-12-18-model-review.md) found no recency weighting best
for margins and a short curve best for totals. `RECENCY` now drives AdjO/AdjD and
`RECENCY_TEMPO` drives tempo, so the two can be set apart. For every pair of curves this
rebuilds each season's prior the way `quant prior` does (data-only final of the season before,
under the same curves), rates every game day out of sample and scores the raw projections.

    python -m lab.studies.ratings_recency            # the grid, explore 2016-2025 + holdout 2026-27
    python -m lab.studies.ratings_recency --prior    # 2027: committed prior vs a data-only rebuild

Explore picks the setting; the holdout is read once. Write-up: lab/findings/2026-12-19-ratings-recency.md.
"""
import argparse
import statistics as st
from datetime import date, timedelta

from lab.studies import model_daily
from lab.studies.ratings_backtest import backtest
from quant import config as C
from quant.data import gamelog, ratings as rt

EXPLORE = list(range(2016, 2026))
HOLDOUT = [2026, 2027]
NONE = (10_000, 10_001, 1.0)   # every game counts fully
CURVES = {"current (40,80,.6)": (40, 80, 0.6), "none": NONE, "(20,60,.5)": (20, 60, 0.5),
          "(14,42,.5)": (14, 42, 0.5), "(10,30,.3)": (10, 30, 0.3)}
GRID = [("current (40,80,.6)", t) for t in CURVES] + [("none", t) for t in CURVES]


def data_only_prior(season: int) -> dict:
    """What `quant prior --season <season>` builds: last season's final, no prior of its own."""
    last = gamelog.load(season - 1)
    if not last:
        return {}
    final = rt.compute(last, gamelog.season_days(season - 1)[1] + timedelta(days=1), {})
    return {r["team"]: r for r in rt.make_prior(final)}


def pooled(results: list[dict]) -> tuple[int, float, float]:
    n = sum(r["games"] for r in results)
    return (n, sum(r["margin_mae"] * r["games"] for r in results) / n,
            sum(r["total_mae"] * r["games"] for r in results) / n)


def grid() -> None:
    seasons = EXPLORE + HOLDOUT
    print(f"{'AdjO/AdjD recency':<20} {'tempo recency':<20} {'explore margin/total':>22} {'holdout margin/total':>22}")
    for eff, tempo in GRID:
        C.RECENCY, C.RECENCY_TEMPO = CURVES[eff], CURVES[tempo]
        priors = {s: data_only_prior(s) for s in seasons}
        rated = model_daily.many(seasons, priors)
        res = {s: backtest(s, prior=priors[s], rated=rated[s]) for s in seasons if s in rated}
        ex, ho = pooled([res[s] for s in EXPLORE if s in res]), pooled([res[s] for s in HOLDOUT if s in res])
        print(f"{eff:<20} {tempo:<20} {ex[1]:>10.3f} / {ex[2]:<9.3f} {ho[1]:>10.3f} / {ho[2]:<9.3f}  "
              f"n={ex[0]}/{ho[0]}", flush=True)


def prior_check() -> None:
    season = 2027
    committed = rt.load_prior(season)
    rebuilt = data_only_prior(season)
    first = date.fromisoformat(gamelog.load(season)[0]["date"])
    print(f"{season} to date, raw projections (margin MAE / total MAE / games)")
    for label, prior in (("committed prior", committed), ("data-only prior", rebuilt)):
        rated = model_daily.season_days(season, prior)
        for start, what in ((first, "from day 1"), (first + timedelta(days=14), "after 2 weeks")):
            r = backtest(season, start, prior=prior, rated=rated)
            print(f"  {label:<16} {what:<14} {r['margin_mae']:.3f} / {r['total_mae']:.3f} / {r['games']}")
    common = sorted(set(committed) & set(rebuilt))
    d = [abs((committed[t]["adjoe"] - committed[t]["adjde"]) - (rebuilt[t]["adjoe"] - rebuilt[t]["adjde"]))
         for t in common]
    sd = {k: st.pstdev([p["adjoe"] - p["adjde"] for p in pr.values()]) for k, pr in
          (("committed", committed), ("rebuilt", rebuilt))}
    print(f"  {len(common)} teams in both; mean |AdjEM change| {st.mean(d):.2f}; "
          f"AdjEM spread (SD) committed {sd['committed']:.2f}, data-only {sd['rebuilt']:.2f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prior", action="store_true", help="2027 prior check instead of the grid")
    a = ap.parse_args()
    prior_check() if a.prior else grid()


if __name__ == "__main__":
    main()
