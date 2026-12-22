"""How much of a free throw ends a possession? Walk-forward projection error by weight (#12).

Each weight rebuilds the whole chain: last season's data-only final becomes the prior, every
morning is rated from earlier games, and the plain efficiency projection is graded on the result.

    python -m lab.studies.ft_weight

Write-up: lab/findings/2026-12-22-ft-weight.md.
"""
import statistics as st
from datetime import date, timedelta
from multiprocessing import Pool

from quant.data import gamelog, ratings as rt
from quant.model import project

WEIGHTS = (0.40, 0.44, 0.475, 0.51)
EXPLORE, HOLDOUT = range(2019, 2024), range(2024, 2028)
SKIP_DAYS = 14


def job(a: tuple[float, int]) -> tuple[float, int, list[tuple[str, float, float]]]:
    w, season = a
    rt.possessions = lambda r, s: r[f"{s}_fga"] - r[f"{s}_orb"] + r[f"{s}_to"] + w * r[f"{s}_fta"]
    last, rows = gamelog.load(season - 1), gamelog.load(season)
    final = rt.compute(last, gamelog.season_days(season - 1)[1] + timedelta(days=1), {})
    prior = {r["team"]: r for r in rt.make_prior(final)}
    out, warm, keys = [], None, rt.Rating.__dataclass_fields__
    for i, d in enumerate(sorted({r["date"] for r in rows})):
        warm = rt.compute(rows, date.fromisoformat(d), prior, warm=warm)
        if i < SKIP_DAYS:
            continue
        R = {t: rt.Rating(**{k: p[k] for k in keys}) for t, p in warm.items()}
        lg = rt.league(R)
        for r in rows:
            if r["date"] == d and r["home"] in R and r["away"] in R:
                p = project(R[r["home"]], R[r["away"]], lg, r["neutral"])
                out.append((r["game_id"], abs(r["h_pts"] - r["a_pts"] - p.margin), abs(r["h_pts"] + r["a_pts"] - p.total)))
    return w, season, out


def main() -> None:
    with Pool(4) as pool:
        res = pool.map(job, [(w, s) for s in (*EXPLORE, *HOLDOUT) for w in WEIGHTS], chunksize=1)
    err = {w: {s: {g: (m, t) for g, m, t in out} for w2, s, out in res if w2 == w} for w in WEIGHTS}
    print("error vs 0.475, points per game (negative = better), with 95% paired intervals")
    for name, seasons in (("explore 2019-2023", EXPLORE), ("holdout 2024-2027", HOLDOUT)):
        base = {(s, g): v for s in seasons for g, v in err[0.475][s].items()}
        print(f"\n{name}: {len(base)} games, margin MAE {st.mean(v[0] for v in base.values()):.3f}, total MAE {st.mean(v[1] for v in base.values()):.3f}")
        for w in WEIGHTS:
            cells = []
            for k in (0, 1):
                d = [err[w][s][g][k] - v[k] for (s, g), v in base.items() if g in err[w][s]]
                cells.append(f"{st.mean(d):+.4f} ±{1.96 * st.stdev(d) / len(d) ** .5:.4f}")
            print(f"  {w:<6} margin {cells[0]}   total {cells[1]}")


if __name__ == "__main__":
    main()
