"""Does the market remember what it said? Teams rated from past closing lines alone, against new openers.

Pre-registered in lab/IDEAS.md ("Does the market remember what it said?"). No score and no box score goes
into the market number. Its settings are chosen by how well it predicts the next closing line before 2024.
The same file in both desks.

    python -m lab.studies.market_memory [--tune]     # --tune redoes the settings search (a few minutes)
"""
import math
import os
import pickle
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # one core a worker
import numpy as np  # noqa: E402

from lab.studies import predicted_move as PM  # noqa: E402
from lab.studies.clv_value import SIDES, boot, pct  # noqa: E402
from quant import config as C  # noqa: E402
from quant.betting import markets, shadow  # noqa: E402
from quant.data import gamelog  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "out" / "market_memory"
SEASONS = range(2015, 2028)
TUNE_TO, EXPLORE_TO, MIN_GAMES = 2023, 2021, 3
HALF_LIVES, SHRINK, CARRY = (10, 20, 40, 80, None), (.5, 1, 2, 4), (0, .5, .8)
CLOSE = {"spread": "close_spread", "total": "close_total"}
BACK = (2, 3, 4, 6)


def lined(season: int, market: str) -> list[dict]:
    """This season's games with a trusted close, oldest first. `y`: the close toward home / over."""
    out = []
    for r in gamelog.load(season) if gamelog.path(season).exists() else []:
        c = r[CLOSE[market]]
        if c is not None and not (market == "spread" and "close_" in (r["line_flag"] or "")):
            out.append({**r, "y": -c if market == "spread" else c})
    return sorted(out, key=lambda r: (r["date"], r["game_id"]))


def numbers(market: str, half: float | None, shrinks, carries, seasons=SEASONS):
    """{(shrink, carry): {game_id: market number}}: ridge ratings from closes before the evening the opener posts."""
    combos = [(s, c) for s in shrinks for c in carries]
    out, last = {k: {} for k in combos}, {k: {} for k in combos}
    for season in seasons:
        games = lined(season, market)
        if len(games) < 200:  # no lines this season: nothing to carry into the next
            last = {k: {} for k in combos}
            continue
        teams = {t: i for i, t in enumerate(sorted({g[s] for g in games for s in ("home", "away")}))}
        n = len(teams)
        X, y = np.zeros((len(games), n + 1)), np.array([g["y"] for g in games], float)
        for j, g in enumerate(games):
            X[j, teams[g["home"]]] += 1
            X[j, teams[g["away"]]] += -1 if market == "spread" else 1
            X[j, n] = float(not g["neutral"]) if market == "spread" else 1.0  # home court / the league's level
        day = np.array([date.fromisoformat(g["date"]).toordinal() for g in games])
        prior = {k: np.array([k[1] * last[k].get(t, 0.0) for t in teams] + [0.0]) for k in combos}

        def solve(upto: int, today: int) -> dict:
            w = np.ones(upto) if half is None else .5 ** ((today - day[:upto]) / half)
            W = X[:upto] * w[:, None]
            A, b, fits = X[:upto].T @ W, W.T @ y[:upto], {}
            for s in shrinks:
                ridge = np.full(n + 1, float(s))
                ridge[n] = 1e-3
                B = np.stack([b + ridge * prior[(s, c)] for c in carries], 1)
                S = np.linalg.solve(A + np.diag(ridge), B)
                fits.update({(s, c): S[:, i] for i, c in enumerate(carries)})
            return fits

        seen = np.cumsum(np.abs(X[:, :n]), 0)
        for d in sorted(set(day)):
            upto = int(np.searchsorted(day, d - 1))  # closes dated before the evening before
            if upto < 20:
                continue
            fits = solve(upto, d)
            for j in range(*np.searchsorted(day, [d, d + 1])):
                h, a = teams[games[j]["home"]], teams[games[j]["away"]]
                if min(seen[upto - 1, h], seen[upto - 1, a]) >= MIN_GAMES:
                    for k, f in fits.items():
                        out[k][games[j]["game_id"]] = float(X[j] @ f)
        final = solve(len(games), int(day[-1]) + 1)
        last = {k: dict(zip(teams, f[:n])) for k, f in final.items()}
    return out


def _search(job) -> list[tuple]:
    market, half = job
    seasons = range(2015, TUNE_TO + 1)
    got = numbers(market, half, SHRINK, CARRY, seasons)
    y = {g["game_id"]: g["y"] for s in seasons for g in lined(s, market)}
    return [(sum((v - y[i]) ** 2 for i, v in m.items()) / len(m), len(m), half, *k) for k, m in got.items()]


def tuned(refresh: bool) -> dict[str, tuple]:
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "settings.pkl"
    if f.exists() and not refresh:
        return pickle.loads(f.read_bytes())
    jobs = [(m, h) for m in SIDES for h in HALF_LIVES]
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        found = list(pool.map(_search, jobs))
    best = {}
    for m in SIDES:
        rows = sorted((r for (jm, _), rs in zip(jobs, found) if jm == m for r in rs), key=lambda r: r[0])
        print(f"{m}: best settings by error against the next close, seasons to {TUNE_TO} (half-life, shrink, carry)")
        for e, n, *k in (*rows[:3], rows[-1]):
            print(f"    {str(tuple(k)):<20} off by {math.sqrt(e):.3f} points (n={n})")
        best[m] = tuple(rows[0][2:])
    f.write_bytes(pickle.dumps(best))
    return best


def _numbers(job):
    market, (half, shrink, carry) = job
    return numbers(market, half, (shrink,), (carry,))[(shrink, carry)]


def corr(ps: list[dict]) -> str:
    ps = [p for p in ps if p["move"] is not None]
    return f"{np.corrcoef([p['toward'] for p in ps], [p['move'] for p in ps])[0, 1]:+.3f}"


def opener(games: list[dict], num: dict[str, dict]) -> None:
    print("\nTEST A. THE PREDICTED MOVE, with and without the market number, same games")
    for m in SIDES:
        bad = {"spread": ("open_side", "open_flip"), "total": ("open_total",)}[m]
        flagged = {r["game_id"] for s in (2026, 2027) for r in gamelog.load(s) if any(b in (r["line_flag"] or "") for b in bad)}
        G = [g for g in games if g["game_id"] in num[m] and g["game_id"] not in flagged and g["gaps"].get(m) and g["open"][PM.KEY[m]] is not None]
        for g in G:
            g["mgap"] = num[m][g["game_id"]] + (g["open"]["home_spread"] if m == "spread" else -g["open"]["total"])
        fair = m in C.WORTH_FAIR
        print(f"\n{m.upper()}S, {len(G)} games, close {'passed' if fair else 'FAILED the fairness test: real ROI must be above zero too'}")
        moves = [(g["mgap"], PM.moved(g, m)) for g in G if PM.moved(g, m) is not None]
        for lo, hi in ((0, 1), (1, 2), (2, 3), (3, 5), (5, 99)):
            b = [mv * (1 if x > 0 else -1) for x, mv in moves if lo <= abs(x) < hi]
            if b:
                print(f"    opener {lo}-{hi} points off the market number: {len(b):>5} games, line then moved {sum(b) / len(b):+.2f} toward it")
        print(f"  {'':<34}{'n':>6} (2026/27)  {'expected ROI':<26}{'2026':<26}{'2027':<26}{'real ROI':<26}expected a week")
        for name in ("without", "with"):
            P, b = PM.predict([{**g, "extra": {m: (g["mgap"],)}} if name == "with" else g for g in G], m)
            print(f"  {name} the market number: correlation with the real move {corr(P)}, "
                  + ", ".join(f"{s} {corr([p for p in P if p['season'] == s])}" for s in (2026, 2027)))
            for cut in PM.CUTS:
                bets = [p for p in P if p["pred"] > cut]
                PM.line(f"predicted worth > {cut:.0%}" + ("  MAIN" if not cut else ""), bets)
                if not cut:
                    print("      real by season: " + ", ".join(f"{s} {pct(boot([p for p in bets if p['season'] == s], lambda r: r['real']))}" for s in (2026, 2027)))
        k = len(G[0]["gaps"][m])
        print(f"  last fit: a point of market gap moves the line {b[k]:+.3f}, {b[2 * k + 1]:+.3f} more from January")


def close(num: dict[str, dict]) -> None:
    print(f"\nTEST B. BET THE CLOSE back toward the market number, or with the close against it (explore to {EXPLORE_TO})")
    for m in SIDES:
        rows = []
        for s in SEASONS:
            for g in lined(s, m):
                if g["game_id"] in num[m]:
                    gap = num[m][g["game_id"]] - g["y"]
                    line = {"home_spread": g["close_spread"], "home_price": g["close_home_price"], "away_price": g["close_away_price"],
                            "total": g["close_total"], "over_price": g["close_over_price"], "under_price": g["close_under_price"]}
                    for how in ("back", "follow"):
                        side = SIDES[m][(gap > 0) != (how == "back")]
                        res = markets.grade(m, side, shadow.side_line(line, m, side), g["h_pts"], g["a_pts"])
                        pay = {"W": markets.payout(shadow.side_price(line, side) or C.DEFAULT_PRICE), "L": -1.0}.get(res, 0.0)
                        rows.append({"season": s, "date": g["date"], "gap": abs(gap), "how": how, "res": res, "pay": pay})

        def show(how, k, keep):
            b = [r for r in rows if r["how"] == how and r["gap"] >= k and keep(r["season"])]
            w, l = (sum(r["res"] == x for r in b) for x in "WL")
            p = w / (w + l) if w + l else 0
            z = (p - .5) / math.sqrt(.25 / (w + l)) if w + l else 0
            return p, .5 * math.erfc(z / math.sqrt(2)), w + l, b
        found = []
        for how in ("back", "follow"):
            for k in BACK:
                p, pv, n, _ = show(how, k, lambda s: s <= EXPLORE_TO)
                found.append((pv, how, k, p, n))
                print(f"  {m:<7}{how:<7}{k}+ points   explore {p:.1%} ({n})  p={pv:.3f}")
        pv, how, k, p, n = min(found)
        if p < .5238 or pv >= .05:
            print(f"  {m}: best is {how} {k}+, {p:.1%}, p={pv:.3f}: FAILS explore, holdout not opened")
            continue
        p, _, n, b = show(how, k, lambda s: s > EXPLORE_TO)
        print(f"  {m}: {how} {k}+ goes to the holdout: {p:.1%} ({n}), ROI {pct(boot(b, lambda r: r['pay']))}  {'PASSES' if p > .5238 and n >= 200 else 'FAILS'}")


def main() -> None:
    best = tuned("--tune" in sys.argv)
    print("settings (half-life, shrink, carry):", best)
    with ProcessPoolExecutor(2) as pool:
        num = dict(zip(SIDES, pool.map(_numbers, best.items())))
    f = OUT / "games.pkl"
    logs = [gamelog.path(s) for s in (2026, 2027)]
    if not f.exists() or any(f.stat().st_mtime < p.stat().st_mtime for p in logs):
        f.write_bytes(pickle.dumps(PM.games()[0]))
    games = pickle.loads(f.read_bytes())
    opener(sorted(games, key=lambda g: (g["date"], g["game_id"])), num)
    close(num)


if __name__ == "__main__":
    main()
