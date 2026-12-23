"""Do college totals follow the league's scoring? Pre-registered in lab/IDEAS.md (2026-12-23, #57).

Two changes to the edge total, both blind to betting lines:
  recent   add this season's average miss so far (day 14 on), weighted by age and shrunk toward zero
  center   pull toward the league's own rated scoring (efficiency x pace) instead of a fixed number

    python -m lab.studies.league_level            # choose a version on 2016-2023 (later seasons stay closed)
    python -m lab.studies.league_level holdout    # test 1: the chosen one against the live formula, 2024-2027
    python -m lab.studies.league_level bets       # test 2: the opener totals rules, evening-before information
"""
import pickle
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np

from lab.studies.clv_value import boot, pct
from lab.studies.honest_opener import eve

OUT = Path(__file__).resolve().parents[1] / "out" / "league_level.pkl"
EXPLORE, HOLDOUT, DK = range(2016, 2024), range(2024, 2028), (2026, 2027)
GRID = [(h, k) for h in (3, 5, 10, 20, 40) for k in (50, 100, 200, 400)]
_ROWS: list[dict] = []


def level(g) -> float:
    """The league's rated scoring that morning: points in an average game."""
    return 2 * g["lg_eff"] * g["lg_tempo"] / 100


def _fold(job) -> dict:
    """Fit on `train` seasons, project `test` seasons: {game_id: (live total, league-center total)}."""
    from lab.studies import model_edge as ME
    train_s, test_s = job
    train, test = ([g for g in _ROWS if g["season"] in s] for s in (train_s, test_s))
    params = ME.fit_predict(train, test[:1])["_edge_params"]
    X, Z = (np.array([ME.edge_features(g, params)[1] for g in part]) for part in (train, test))
    y, lt, lz = np.array([g["total"] for g in train], float), np.array([level(g) for g in train]), np.array([level(g) for g in test])
    live = Z @ ME.ols(X, y, ridge=10.0)
    for M, lv in ((X, lt), (Z, lz)):
        M[:, 1] -= lv
    center = lz + Z @ ME.ols(X, y - lt, ridge=10.0)
    return {g["game_id"]: (float(a), float(b)) for g, a, b in zip(test, live, center)}


def folds() -> dict:
    """{"rows": light game rows, "explore": leave-one-season-out totals, "holdout": totals from a 2016-2023 fit}."""
    if OUT.exists():
        return pickle.loads(OUT.read_bytes())
    from lab.studies import model_edge as ME
    _ROWS[:] = ME.frame()
    jobs = [([y for y in EXPLORE if y != s], [s]) for s in EXPLORE] + [(list(EXPLORE), list(HOLDOUT))]
    with ProcessPoolExecutor(4) as pool:  # forked, so the workers share _ROWS
        parts = list(pool.map(_fold, jobs))
    doc = {"rows": [{k: g[k] for k in ("game_id", "season", "date", "total")} | {"close": g["close_t"]} for g in _ROWS],
           "explore": {k: v for p in parts[:-1] for k, v in p.items()}, "holdout": parts[-1]}
    OUT.write_bytes(pickle.dumps(doc))
    return doc


def corrections(rows, base: dict, half: float, k: float, asof=lambda d: d) -> dict[str, float]:
    """{date: correction} for one season: the shrunk, age-weighted miss of the games before asof(date)."""
    by = defaultdict(lambda: [0.0, 0])
    for r in rows:
        by[r["date"]][0] += r["total"] - base[r["game_id"]]
        by[r["date"]][1] += 1
    days, out = {d: date.fromisoformat(d).toordinal() for d in by}, {}
    for d in by:
        now = asof(d)
        t, s, n = date.fromisoformat(now).toordinal(), 0.0, 0.0
        for e, (miss, games) in by.items():
            if e < now:
                w = 0.5 ** ((t - days[e]) / half)
                s, n = s + w * miss, n + w * games
        out[d] = s / (n + k)
    return out


def predict(rows, totals, center: bool, recent) -> dict[str, float]:
    base = {r["game_id"]: totals[r["game_id"]][int(center)] for r in rows}
    c = corrections(rows, base, *recent) if recent else defaultdict(float)
    return {r["game_id"]: base[r["game_id"]] + c[r["date"]] for r in rows}


def name(center, recent) -> str:
    return " + ".join((["league center"] if center else []) + (["recent misses, half-life %dd, shrink %d" % recent] if recent else [])) or "live formula"


def seasons(doc, years) -> dict[int, list[dict]]:
    out = defaultdict(list)
    for r in doc["rows"]:
        if r["season"] in years:
            out[r["season"]].append(r)
    return out


def choose(verbose=True):
    doc = folds()
    S, res = seasons(doc, EXPLORE), []
    for center in (False, True):
        for recent in [None, *GRID]:
            e = {}
            for s, R in S.items():
                p = predict(R, doc["explore"], center, recent)
                e[s] = [(r["total"] - p[r["game_id"]]) ** 2 for r in R]
            res.append((sum(map(sum, e.values())) / sum(map(len, e.values())), center, recent, {s: sum(v) / len(v) for s, v in e.items()}))
    live = next(r for r in res if not r[1] and not r[2])
    res.sort(key=lambda r: r[0])
    if verbose:
        print(f"Squared error on 2016-2023, each season graded by the other seven ({sum(map(len, S.values()))} games). Change against the live formula:")
        for mse, c, k, by in res[:6] + [r for r in res[6:] if not r[2]]:
            print(f"  {name(c, k):<56}{mse:8.2f} {mse - live[0]:+6.2f}   " + " ".join(f"{s} {v - live[3][s]:+5.2f}" for s, v in by.items()))
    return res[0][1], res[0][2]


def holdout() -> None:
    center, recent = choose(False)
    print("Chosen on 2016-2023:", name(center, recent))
    if not center and not recent:
        return print("The live formula won. Dead; 2024-2027 not opened.")
    doc, rows = folds(), []
    for s, R in seasons(doc, HOLDOUT).items():
        p0, p1 = predict(R, doc["holdout"], False, None), predict(R, doc["holdout"], center, recent)
        rows += [{**r, "a": r["total"] - p0[r["game_id"]], "b": r["total"] - p1[r["game_id"]]} for r in R]
    m = lambda R, f: sum(map(f, R)) / len(R)  # noqa: E731
    print(f"{'':<14}{'games':>6}{'live bias':>11}{'new bias':>10}{'live MSE':>10}{'new MSE':>9}{'live MAE':>10}{'new MAE':>9}   change in squared error [95%]")
    for label, R in [(str(s), [r for r in rows if r["season"] == s]) for s in HOLDOUT] + [("all", rows)]:
        d = boot(R, lambda r: r["b"] ** 2 - r["a"] ** 2)
        print(f"  {label:<12}{len(R):>6}{m(R, lambda r: r['a']):>+11.2f}{m(R, lambda r: r['b']):>+10.2f}{m(R, lambda r: r['a'] ** 2):>10.1f}{m(R, lambda r: r['b'] ** 2):>9.1f}"
              f"{m(R, lambda r: abs(r['a'])):>10.2f}{m(R, lambda r: abs(r['b'])):>9.2f}   {d[0]:+.2f} [{d[1]:+.2f}, {d[2]:+.2f}]")


def bets() -> None:
    """The replay's own bets, with its walk-forward totals swapped for the new version's."""
    from lab.studies import honest_opener as HO
    from quant.betting import shadow
    center, recent = choose(False)
    if center:
        raise SystemExit("the league center needs its own evening fit: write it before running this")
    old, S = HO.projections(), seasons(folds(), DK)
    new = {"morning": old["morning"], "evening": dict(old["evening"])}
    for R in S.values():
        base = {r["game_id"]: old["morning"][r["game_id"]]["edge"][1] for r in R}
        fix = corrections(R, base, *recent, asof=eve)
        for r in R:
            if r["game_id"] in new["evening"]:
                p = new["evening"][r["game_id"]]
                new["evening"][r["game_id"]] = {**p, "edge": (p["edge"][0], p["edge"][1] + fix[r["date"]])}
    rules = [shadow.BY_ID["edge-total-open"], shadow.BY_ID["edge-luck-total-open"]]
    for label, doc in (("old total", old), ("new total", new)):
        HO.projections = lambda seasons=None, doc=doc: doc
        B = HO.open_bets(rules)
        for rule in rules:
            b = [x for x in B if x["rule"] == rule.id and x["worth"] is not None]
            for part, X in (("2026", [x for x in b if x["season"] == 2026]), ("2027", [x for x in b if x["season"] == 2027]), ("both", b)):
                w, l = (sum(x["result"] == k for x in X) for k in "WL")
                over = sum(x["side"] == "over" for x in X)
                print(f"  {rule.id:<22}{label:<11}{part:<5} {w}-{l:<5} overs {over:<4} move {sum(x['clv'] for x in X) / len(X):+.2f}  expected {pct(boot(X, lambda x: x['worth']))}  real {pct(boot(X, lambda x: x['profit']))}")


if __name__ == "__main__":
    {"holdout": holdout, "bets": bets}.get((sys.argv[1:] or [""])[0], choose)()
