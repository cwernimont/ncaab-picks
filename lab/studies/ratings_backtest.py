"""How well do our ratings predict games they haven't seen?

Every game day of a season, rate all teams from the games played before that day,
then project that day's games with the live model (quant.model.project, raw, before
slate calibration) and score the misses. Run it to check any change to the ratings
settings in quant/config.py (RECENCY, PRIOR_GAMES, PRIOR_REGRESS, HCA_EFF).

    python -m lab.studies.ratings_backtest 2026          # one season, current settings
    python -m lab.studies.ratings_backtest 2016-2027     # many seasons (parallel, cached)
    python -m lab.studies.ratings_backtest 2027 --grid   # compare prior settings

Daily ratings come from lab.studies.model_daily (warm-started, cached in lab/out/daily).
Games in a season's first two weeks are skipped unless --start says otherwise.

Yardsticks for college basketball margins: the closing line misses by ~8.5-9
points on average; good public rating systems by ~9-9.5.
"""
import argparse
import statistics as st
from datetime import date, timedelta

from lab.studies import model_daily
from quant import config as C
from quant.data import gamelog, ratings as rt
from quant.model import project


def prior_from(season: int) -> dict[str, dict]:
    """The prior `python -m quant prior` would write, at the current PRIOR_REGRESS."""
    last = season - 1
    rows = gamelog.load(last)
    if not rows:
        return rt.load_prior(season)
    final = rt.compute(rows, gamelog.season_days(last)[1] + timedelta(days=1), {})  # data-only, as `quant prior`
    return {r["team"]: r for r in rt.make_prior(final)}


def backtest(season: int, start: date | None = None, prior: dict | None = None,
             rated: dict | None = None) -> dict:
    rows = gamelog.load(season)
    rated = rated or model_daily.season_days(season, prior)
    first = date.fromisoformat(rows[0]["date"])
    day = (start or first + timedelta(days=14)).isoformat()
    miss_m, miss_t, right = [], [], []
    for d in sorted(rated):
        if d < day:
            continue
        ratings = {t: model_daily.rating(t, v) for t, v in rated[d].items()}
        lg = rt.league(ratings)
        for r in (x for x in rows if x["date"] == d):
            if r["home"] not in ratings or r["away"] not in ratings:
                continue  # a team with no games yet and no prior
            p = project(ratings[r["home"]], ratings[r["away"]], lg, r["neutral"])
            margin, total = r["h_pts"] - r["a_pts"], r["h_pts"] + r["a_pts"]
            miss_m.append(abs(p.margin - margin))
            miss_t.append(abs(p.total - total))
            right.append((p.margin > 0) == (margin > 0))
    n = len(miss_m)
    return {"games": n, "margin_mae": st.mean(miss_m), "total_mae": st.mean(miss_t),
            "winner_pct": sum(right) / n, "bias_note": "raw projections, no slate calibration"}


def show(label: str, s: dict) -> None:
    print(f"  {label:<34} n={s['games']:<5} margin MAE {s['margin_mae']:.2f}  "
          f"total MAE {s['total_mae']:.2f}  winners {s['winner_pct']:.1%}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("season", help="a season or a range, e.g. 2027 or 2016-2027")
    ap.add_argument("--grid", action="store_true", help="compare preseason-prior settings")
    ap.add_argument("--start", type=date.fromisoformat)
    a = ap.parse_args()
    lo, _, hi = a.season.partition("-")
    seasons = list(range(int(lo), int(hi or lo) + 1))
    if not a.grid or len(seasons) > 1:
        print("Daily out-of-sample predictions, current settings")
        rated = model_daily.many(seasons)
        for s in seasons:
            if s in rated:
                show(f"{s}", backtest(s, a.start, rated=rated[s]))
        return
    a.season = seasons[0]
    print(f"Season {a.season}, daily out-of-sample predictions")
    base = (C.PRIOR_GAMES, C.PRIOR_REGRESS, C.RECENCY)
    show("no prior", backtest(a.season, a.start, prior={}))
    for regress in (0.2, 0.3, 0.45):
        C.PRIOR_REGRESS = regress
        prior = prior_from(a.season)
        for games in (1.5, 3, 5, 8):
            C.PRIOR_GAMES = games
            show(f"prior {games:g} games, regress {regress:.0%}", backtest(a.season, a.start, prior))
    C.PRIOR_GAMES, C.PRIOR_REGRESS, C.RECENCY = base


if __name__ == "__main__":
    main()
