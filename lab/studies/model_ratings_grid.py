"""Grid over the ratings settings (home court, recency curve, preseason prior), every season.

For each setting: rebuild the chain of preseason priors (season N's prior from season N-1's
final ratings, as `python -m quant prior` does), rebuild every game day's morning ratings
(lab.studies.model_daily, cached), project every game with the live formula and score it
against the result and against the closing line.

    python -m lab.studies.model_ratings_grid              # the whole grid (~1 min per setting)
    python -m lab.studies.model_ratings_grid hca          # one family: hca | recency | prior

Explore = 2016-2025 (2015 has no prior: no 2014 data), holdout = 2026-2027. "early" = a
season's first 30 days, where the prior matters most.
"""
import sys
from datetime import timedelta

import numpy as np

from lab.studies import model_daily
from lab.studies.model_review import proj
from quant import config as C
from quant.data import gamelog, ratings as rt

SEASONS = range(2015, 2028)
EXPLORE = range(2016, 2026)
HOLDOUT = (2026, 2027)


def chain_priors(seasons=SEASONS, final_with_prior: bool = True) -> dict[int, dict]:
    """Every season's prior under the current settings, built from the season before."""
    priors: dict[int, dict] = {seasons[0]: {}}
    for s in seasons[1:]:
        last = s - 1
        rows = gamelog.load(last)
        end = gamelog.season_days(last)[1] + timedelta(days=1)
        final = rt.compute(rows, end, priors.get(last, {}) if final_with_prior else {})
        priors[s] = {r["team"]: r for r in rt.make_prior(final)}
    return priors


def evaluate(label: str, priors: dict | None = None, hca_proj: float | None = None) -> dict:
    priors = priors if priors is not None else chain_priors()
    rows = model_daily.games(SEASONS, priors=priors)
    out = {}
    for part, seasons in (("explore", EXPLORE), ("holdout", HOLDOUT)):
        for when, ok in (("early", lambda g: g["season_day"] < 30), ("rest", lambda g: g["season_day"] >= 30),
                         ("all", lambda g: True)):
            gs = [g for g in rows if g["season"] in seasons and ok(g)]
            pm = np.array([proj(g, hca_proj)[0] for g in gs])
            pt = np.array([proj(g, hca_proj)[1] for g in gs])
            m = np.array([g["margin"] for g in gs])
            t = np.array([g["total"] for g in gs])
            # market lines only: DraftKings, or ESPN consensus away from neutral sites (see model_review)
            lined = np.array([g["close_spread"] is not None and (g["book"] == "DraftKings" or (
                g["book"] == "consensus" and not g["neutral"])) for g in gs])
            cl = np.array([-g["close_spread"] if g["close_spread"] is not None else np.nan for g in gs])
            home = np.array([not g["neutral"] for g in gs]) & lined
            out[(part, when)] = {
                "n": len(gs), "m_mae": np.mean(abs(pm - m)), "t_mae": np.mean(abs(pt - t)),
                "vs_close": np.mean(abs(pm[lined] - cl[lined])),
                "home_gap": np.mean(pm[home] - cl[home]),
                "slope": (pm @ m) / (pm @ pm)}
    cells = []
    for part in ("explore", "holdout"):
        e, r, a = out[(part, "early")], out[(part, "rest")], out[(part, "all")]
        cells.append(f"{part}: margin {a['m_mae']:.3f} (early {e['m_mae']:.2f}) total {a['t_mae']:.3f} "
                     f"|model-close| {a['vs_close']:.3f} home-lean {a['home_gap']:+.2f} slope {a['slope']:.3f}")
    print(f"  {label:<34} " + "  ||  ".join(cells), flush=True)
    return out


def with_settings(label, **kw):
    saved = {k: getattr(C, k) for k in kw}
    for k, v in kw.items():
        setattr(C, k, v)
    try:
        return evaluate(label)
    finally:
        for k, v in saved.items():
            setattr(C, k, v)


def grid_hca():
    print("\n-- home court (ratings and projection both use HCA_EFF) --")
    for h in (0.008, 0.010, 0.011, 0.012, 0.014):
        with_settings(f"HCA_EFF {h}", HCA_EFF=h)


def grid_recency():
    print("\n-- recency (full weight to A days, sliding to floor F at B days) --")
    for r in ((999, 1000, 1.0), (60, 120, 0.7), (30, 90, 0.5), (20, 60, 0.5), (14, 60, 0.3)):
        with_settings(f"RECENCY {r}", RECENCY=r)


def grid_prior():
    print("\n-- preseason prior (weight in games, regression to the mean) --")
    evaluate("current, last final built w/o prior", priors=chain_priors(final_with_prior=False))
    for pg, pr in ((2.0, 0.3), (8.0, 0.3), (12.0, 0.3), (5.0, 0.2), (5.0, 0.45), (8.0, 0.45)):
        with_settings(f"PRIOR_GAMES {pg:g} REGRESS {pr}", PRIOR_GAMES=pg, PRIOR_REGRESS=pr)


def grid_prior_data_only():
    print("\n-- prior from last season's final ratings built WITHOUT last season's prior --")
    saved = C.PRIOR_REGRESS
    for pr in (0.1, 0.2, 0.3):
        C.PRIOR_REGRESS = pr
        evaluate(f"data-only final, REGRESS {pr}", priors=chain_priors(final_with_prior=False))
    C.PRIOR_REGRESS = saved


def grid_final():
    """The recommended package against the current settings, on clean market lines."""
    print("\n-- recommended package vs current --")
    evaluate("current")
    saved = C.HCA_EFF, C.PRIOR_REGRESS
    C.HCA_EFF = 0.012
    evaluate("HCA_EFF 0.012")
    C.PRIOR_REGRESS = 0.2
    evaluate("HCA 0.012 + data-only prior, REGRESS 0.2", priors=chain_priors(final_with_prior=False))
    C.HCA_EFF, C.PRIOR_REGRESS = saved


GRIDS = {"hca": grid_hca, "recency": grid_recency, "prior": grid_prior, "prior2": grid_prior_data_only,
         "final": grid_final}


def main() -> None:
    print(f"Ratings grid. Current: HCA_EFF {C.HCA_EFF}, RECENCY {C.RECENCY}, PRIOR_GAMES {C.PRIOR_GAMES}, "
          f"PRIOR_REGRESS {C.PRIOR_REGRESS}. MAE in points; |model-close| = mean distance from the close;"
          f" home-lean = model minus close on home games; slope: actual margin ~ k x model.")
    for g in sys.argv[1:] or GRIDS:
        GRIDS[g]()


if __name__ == "__main__":
    main()
