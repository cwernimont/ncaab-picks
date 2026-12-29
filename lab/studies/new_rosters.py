"""Do openers miss more on teams with a new roster? Pre-registered in lab/IDEAS.md (#87).

    python -m lab.studies.new_rosters     # needs player minutes: availability.fetch([2025, 2026, 2027]); 2025, ~5,700 summaries, is not in the kept copy
"""
import statistics as st
from collections import defaultdict

import numpy as np

from lab.lines import close_ok, open_ok, open_total_ok
from lab.studies.availability import load_players
from lab.studies.clv_value import boot, pct, value
from quant.data import gamelog

SEASONS, FIRST = (2026, 2027), 5
KEYS = {"spread": ("home_spread", "home_price", "away_price"), "total": ("total", "over_price", "under_price")}


def returning(season: int) -> dict[str, float]:
    """{team: share of last season's minutes played by players seen in its first five games this season}."""
    minutes, before, roster, games = defaultdict(lambda: defaultdict(float)), load_players(season - 1), defaultdict(set), defaultdict(int)
    for r in gamelog.load(season - 1):
        for s in ("home", "away"):
            for pid, _, _, m in (before.get(r["game_id"]) or {}).get(s, []):
                minutes[r[s]][pid] += m
    now = load_players(season)
    for r in sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"])):
        for s in ("home", "away"):
            if r["game_id"] in now and games[r[s]] < FIRST:
                games[r[s]] += 1
                roster[r[s]] |= {p[0] for p in now[r["game_id"]][s]}
    return {t: sum(m for p, m in v.items() if p in roster[t]) / sum(v.values()) for t, v in minutes.items()
            if games[t] == FIRST and sum(v.values()) > 15 * 200}


def table() -> list[dict]:
    out = []
    for s in SEASONS:
        ret = returning(s)
        v = sorted(ret.values())
        print(f"{s}: {len(v)} teams, returning minutes {v[len(v) // 10]:.0%} / {st.median(v):.0%} / {v[-len(v) // 10]:.0%} (tenth, middle, ninetieth)")
        for r in gamelog.load(s):
            if r["date"][5:7] not in ("11", "12") or r["home"] not in ret or r["away"] not in ret:
                continue
            g = {"season": s, "date": r["date"], "game_id": r["game_id"], "h_pts": r["h_pts"], "a_pts": r["a_pts"], "h_ret": ret[r["home"]], "a_ret": ret[r["away"]],
                 "ret": (ret[r["home"]] + ret[r["away"]]) / 2, "move": {},
                 **{w: {"home_spread": r[f"{w}_spread"], "total": r[f"{w}_total"], **{f"{k}_price": r[f"{w}_{k}_price"] for k in ("home", "away", "over", "under")}} for w in ("open", "close")}}
            if None not in (r["open_spread"], r["close_spread"]) and open_ok(r) and close_ok(r):
                g["move"]["spread"] = r["open_spread"] - r["close_spread"]
            if None not in (r["open_total"], r["close_total"]) and open_total_ok(r):
                g["move"]["total"] = r["close_total"] - r["open_total"]
            out.append(g)
    return out


def gap(low, high, f, sims=2000):
    """Mean of f in `low` minus in `high`, with a 95% range from whole days drawn together."""
    days = defaultdict(lambda: np.zeros(4))
    for k, rows in ((0, low), (2, high)):
        for r in rows:
            days[r["date"]][k:k + 2] += (f(r), 1)
    D = np.array(list(days.values()))
    S = D[np.random.default_rng(1223).integers(0, len(D), (sims, len(D)))].sum(1)
    d, t = S[:, 0] / S[:, 1] - S[:, 2] / S[:, 3], D.sum(0)
    return t[0] / t[1] - t[2] / t[3], *np.quantile(d, [.025, .975])


def thirds(rows, key):
    a, b = np.quantile([key(r) for r in rows], [1 / 3, 2 / 3])
    return [r for r in rows if key(r) <= a], [r for r in rows if key(r) >= b]


def main() -> None:
    rows, passed = table(), {}
    for m in KEYS:
        print(f"\nTEST 1, {m}s: size of the open-to-close move, least returning minutes against most")
        ok = []
        for s in SEASONS:
            g = [r for r in rows if r["season"] == s and m in r["move"]]
            low, high = thirds(g, lambda r: r["ret"])
            f = lambda r: abs(r["move"][m])  # noqa: E731
            d, lo, hi = gap(low, high, f)
            ok.append(lo > 0)
            X = np.array([[1, r["ret"], abs(r["open"]["home_spread"] or 0), r["open"]["total"] or 0] for r in g if r["open"]["home_spread"] is not None and r["open"]["total"]])
            y = np.array([f(r) for r in g if r["open"]["home_spread"] is not None and r["open"]["total"]])
            b, res, *_ = np.linalg.lstsq(X, y, rcond=None)
            se = np.sqrt(res[0] / (len(y) - 4) * np.linalg.inv(X.T @ X)[1, 1])
            print(f"  {s}: {st.mean(map(f, low)):.2f} against {st.mean(map(f, high)):.2f} points ({len(low)} and {len(high)} games), difference {d:+.2f} [{lo:+.2f}, {hi:+.2f}]"
                  f"   shown: 10 points more returning minutes = {b[1] / 10:+.3f} (se {se / 10:.3f}) with spread and total held fixed")
        passed[m] = all(ok)
        print(f"  {'PASSES' if passed[m] else 'FAILS'}")
    if not passed["spread"]:
        return print("\nTEST 2 not run: test 1 failed for spreads")
    print("\nTEST 2: at the opener, the team with more returning minutes, third of games where the two differ most")
    ok = []
    for s in SEASONS:
        g = [r for r in rows if r["season"] == s and "spread" in r["move"]]
        b = []
        for r in thirds(g, lambda r: abs(r["h_ret"] - r["a_ret"]))[1]:
            side = "home" if r["h_ret"] > r["a_ret"] else "away"
            b.append(value(r, "spread", side, r["open"]["home_spread"] * (1 if side == "home" else -1), r["open"][f"{side}_price"]))
        e = boot(b, lambda r: r["exp"])
        ok.append(e[1] > 0)
        print(f"  {s}: {len(b)} bets, worth {pct(e)}, real {pct(boot(b, lambda r: r['real']))}")
    print("  PASSES" if all(ok) else "  FAILS")


if __name__ == "__main__":
    main()
