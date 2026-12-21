"""Point-in-time ratings for every game day of many seasons, computed once and cached.

Every backtest needs "the ratings as they stood the morning of each game day". That is one
rt.compute per day, and each day starts from the day before's solution (warm start), so a
whole season takes ~20 s and seasons run in parallel. Results are cached in lab/out/ under
a key of everything that can change them (ratings settings, prior, game log, ratings code),
so a second study on the same settings costs nothing.

    from lab.studies.model_daily import games
    rows = games(range(2015, 2028))   # one dict per D1 game with both teams' morning ratings

Each row: season, date, game_id, home, away, neutral, conf_game, h/a ratings (o, d, t, g =
games played, conf), league (lg_eff, lg_tempo, the live League: mean AdjO and mean tempo),
the result (margin, total, h_pts, a_pts) and the logged lines where known. `book` says whose:
DraftKings open/close from 2026 on; before that ESPN's "consensus" (timing unknown, no
prices) or, for some games, numberFire / TeamRankings, which are other models' projections,
not markets.

    python -m lab.studies.model_daily 2015-2027     # warm the cache, print timings
"""
import hashlib
import inspect
import pickle
import sys
import time
from datetime import date, timedelta
from multiprocessing import Pool
from pathlib import Path

from quant import config as C
from quant.data import gamelog, ratings as rt

OUT = Path(__file__).resolve().parent.parent / "out" / "daily"


def _key(season: int, prior: dict) -> str:
    h = hashlib.sha1()
    h.update(repr((season, C.RECENCY, C.RECENCY_TEMPO, C.PRIOR_GAMES, C.HCA_EFF, rt.SOLVE_TOL)).encode())
    h.update(repr(sorted((t, tuple(sorted(v.items()))) for t, v in prior.items())).encode())
    h.update(inspect.getsource(rt).encode())
    p = gamelog.path(season)
    if p.exists():
        st = p.stat()
        h.update(f"{st.st_size}:{st.st_mtime_ns}".encode())
    return h.hexdigest()[:16]


def season_days(season: int, prior: dict | None = None, verbose: bool = False) -> dict[str, dict]:
    """{date: {team: (adjoe, adjde, adjt, games, conf, rank, record, barthag)}} for every game day."""
    prior = rt.load_prior(season) if prior is None else prior
    OUT.mkdir(parents=True, exist_ok=True)
    cache = OUT / f"{season}-{_key(season, prior)}.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    rows = gamelog.load(season)
    t0 = time.time()
    out, warm = {}, None
    for d in sorted({r["date"] for r in rows}):
        prof = rt.compute(rows, date.fromisoformat(d), prior, warm=warm)
        warm = prof
        out[d] = {t: (p["adjoe"], p["adjde"], p["adjt"], p["games"], p["conf"], p["rank"], p["record"],
                      p["barthag"]) for t, p in prof.items()}
    cache.write_bytes(pickle.dumps(out))
    if verbose:
        print(f"  {season}: {len(out)} days rated in {time.time() - t0:.0f}s", flush=True)
    return out


def rating(team: str, v: tuple) -> rt.Rating:
    """A cached tuple back to the live Rating object."""
    return rt.Rating(team=team, conf=v[4], record=v[6], rank=v[5], adjoe=v[0], adjde=v[1], adjt=v[2],
                     barthag=v[7])


def _job(args):
    season, prior, settings = args
    C.RECENCY, C.RECENCY_TEMPO, C.PRIOR_GAMES, C.HCA_EFF = settings
    return season, season_days(season, prior)


def many(seasons, priors: dict[int, dict] | None = None, workers: int | None = None) -> dict[int, dict]:
    """season_days for several seasons in parallel (settings travel to the workers)."""
    priors = priors or {}
    settings = (C.RECENCY, C.RECENCY_TEMPO, C.PRIOR_GAMES, C.HCA_EFF)
    jobs = [(s, priors.get(s), settings) for s in seasons if gamelog.path(s).exists()]
    if len(jobs) <= 1:
        return dict(map(_job, jobs))
    with Pool(workers) as pool:
        return dict(pool.map(_job, jobs))


_LINE_KEYS = ("open_spread", "close_spread", "open_total", "close_total", "close_home_price",
              "close_away_price", "close_over_price", "close_under_price", "open_home_price",
              "open_away_price", "open_over_price", "open_under_price")


def games(seasons, priors: dict[int, dict] | None = None, min_day: int = 0) -> list[dict]:
    """One row per game with both teams' morning ratings. `min_day`: skip the first N days."""
    seasons = list(seasons)
    rated = many(seasons, priors)
    out = []
    for s in seasons:
        if s not in rated:
            continue
        days = rated[s]
        rows = gamelog.load(s)
        first = date.fromisoformat(rows[0]["date"])
        lg = {}
        for d, R in days.items():
            n = len(R)
            if n:
                lg[d] = (sum(v[0] for v in R.values()) / n, sum(v[2] for v in R.values()) / n)
        for r in rows:
            R = days.get(r["date"]) or {}
            h, a = R.get(r["home"]), R.get(r["away"])
            sd = (date.fromisoformat(r["date"]) - first).days
            if not h or not a or sd < min_day:
                continue
            g = {"season": s, "date": r["date"], "game_id": r["game_id"], "home": r["home"],
                 "away": r["away"], "neutral": r["neutral"], "conf_game": r["conf_game"],
                 "season_day": sd, "h_o": h[0], "h_d": h[1], "h_t": h[2], "h_g": h[3], "h_conf": h[4],
                 "a_o": a[0], "a_d": a[1], "a_t": a[2], "a_g": a[3], "a_conf": a[4],
                 "lg_eff": lg[r["date"]][0], "lg_tempo": lg[r["date"]][1],
                 "h_pts": r["h_pts"], "a_pts": r["a_pts"], "periods": r["periods"],
                 "margin": r["h_pts"] - r["a_pts"], "total": r["h_pts"] + r["a_pts"]}
            g["book"], g["line_flag"] = r.get("book", ""), r.get("line_flag")
            for k in _LINE_KEYS:
                g[k] = r.get(k)
            out.append(g)
    return out


def main() -> None:
    arg = sys.argv[1] if len(sys.argv) > 1 else "2026-2027"
    lo, _, hi = arg.partition("-")
    seasons = range(int(lo), int(hi or lo) + 1)
    t = time.time()
    rated = many(seasons)
    for s, days in rated.items():
        print(f"  {s}: {len(days)} days")
    print(f"{len(rated)} seasons in {time.time() - t:.0f}s")


if __name__ == "__main__":
    main()
