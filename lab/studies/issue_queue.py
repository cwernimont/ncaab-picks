"""Four studies from the issue queue, registered together in lab/IDEAS.md on 2026-12-23.

    python -m lab.studies.issue_queue pace       # 74: unders when a fast team meets a slow one
    python -m lab.studies.issue_queue threes     # 75: big underdogs that live on threes
    python -m lab.studies.issue_queue close      # 76: the luck totals' pick at the closing line
    python -m lab.studies.issue_queue spots      # 77: a higher bar for the card's later spots
"""
import math
import sys
from bisect import bisect_left
from collections import defaultdict
from statistics import NormalDist

import numpy as np

from lab import lines
from quant import config as C
from quant.betting import markets, shadow
from quant.data import gamelog

THROUGH, BOOKS = "2026-12-22", ("DraftKings", "consensus")
rng = np.random.default_rng(23)


def bet(g: dict, market: str, side: str, when: str, **kw) -> dict:
    """One graded bet at the game log's `when` line and its real price (-110 where there is none)."""
    line = g[f"{when}_total"] if market == "total" else g[f"{when}_spread"] * (1 if side == "home" else -1)
    price = int(g.get(f"{when}_{side}_price") or C.DEFAULT_PRICE)
    res = markets.grade(market, side, line, g["h_pts"], g["a_pts"])
    return {"season": g["season"], "date": g["date"], "win": {"W": 1.0, "L": 0.0}.get(res), "need": 1 / (1 + markets.payout(price)),
            "profit": {"W": markets.payout(price), "L": -1.0}.get(res, 0.0), **kw}


def ranged(bets: list[dict], f, sims: int = 4000) -> tuple[float, float, float]:
    """f(sums over days) with its 95% range, whole days resampled. `f` takes {name: summed value}."""
    days = defaultdict(lambda: defaultdict(float))
    for b in bets:
        for k, v in b["sums"].items():
            days[b["date"]][k] += v
    keys = sorted({k for d in days.values() for k in d})
    X = np.array([[d[k] for k in keys] for d in days.values()])
    i = rng.integers(0, len(X), (sims, len(X)))
    draws = [f(dict(zip(keys, X[j].sum(0)))) for j in i]
    return (f(dict(zip(keys, X.sum(0)))), *np.nanpercentile(draws, [2.5, 97.5]))


def show(label: str, bets: list[dict]) -> dict:
    """Prints and returns the record: n, win rate, return with its range, one-sided p against break-even at the real prices."""
    d = [b for b in bets if b["win"] is not None]
    if len(d) < 2:
        print(f"  {label:<34}{len(d):>6}")
        return {"n": len(d), "win": 0.0, "p": 1.0, "roi": 0.0}
    n, w, need = len(d), sum(b["win"] for b in d), sum(b["need"] for b in d)
    z = (w - need) / math.sqrt(sum(b["need"] * (1 - b["need"]) for b in d))
    r = ranged([{**b, "sums": {"p": b["profit"], "n": 1.0}} for b in bets], lambda s: s["p"] / s["n"])
    print(f"  {label:<34}{n:>6} {w / n:6.1%} (needs {need / n:.1%})  return {r[0]:+6.1%} [{r[1]:+.1%}, {r[2]:+.1%}]  p {1 - NormalDist().cdf(z):.3f}")
    return {"n": n, "win": w / n, "p": 1 - NormalDist().cdf(z), "roi": r[0]}


# --- 74 -------------------------------------------------------------------------------------------

def pace() -> None:
    from lab.studies import model_edge as ME
    G = [g for g in ME.frame() if g["close_t"] is not None and g["date"] <= THROUGH]
    ok = True
    for name, years in (("explore 2018-2023", range(2018, 2024)), ("holdout 2026-2027", (2026, 2027))):
        R = [bet(g, "total", "under", "close", gap=abs(g["h_t"] - g["a_t"]), over=g["h_pts"] + g["a_pts"] - g["close_t"]) for g in G if g["season"] in years]
        print(f"{name}: unders at the close by pace gap ({len(R)} games)")
        s = show("gap 5+ (the test)", [b for b in R if b["gap"] >= 5])
        for lab, lo, hi in (("gap under 5", 0, 5), ("gap 3+", 3, 99), ("gap 8+", 8, 99)):
            show(lab, [b for b in R if lo <= b["gap"] < hi])
        for y in years:
            show(f"  {y}, gap 5+", [b for b in R if b["season"] == y and b["gap"] >= 5])
        print(f"  the final total minus the line: gap 5+ {np.mean([b['over'] for b in R if b['gap'] >= 5]):+.2f}, the rest {np.mean([b['over'] for b in R if b['gap'] < 5]):+.2f}")
        ok &= s["win"] > .5238 and s["p"] < .05
        if not ok:
            return print("FAIL" + ("; the holdout stays closed." if name[0] == "e" else ""))
    print("PASS" if s["n"] >= 200 else "FAIL: under 200 holdout games")


# --- 75 -------------------------------------------------------------------------------------------

def dogs(years, when: str) -> list[dict]:
    """Every underdog of 10+ at the line, `heavy` when its share of shots from three is in the top third that morning."""
    out, okay = [], lines.open_ok if when == "open" else lines.close_ok
    for s in years:
        T, day = defaultdict(lambda: [0, 0.0, 0.0]), None
        for r in sorted(gamelog.load(s), key=lambda r: (r["date"], r["game_id"])):
            if r["date"] > THROUGH:
                break
            if r["date"] != day:
                for t, a, f in ([] if day is None else today):
                    T[t][0], T[t][1], T[t][2] = T[t][0] + 1, T[t][1] + a, T[t][2] + f
                day, today = r["date"], []
                shares = sorted(v[1] / v[2] for v in T.values() if v[0] >= 5 and v[2])
            if r["h_fga"] and r["a_fga"]:
                today += [(r["home"], r["h_tpa"], r["h_fga"]), (r["away"], r["a_tpa"], r["a_fga"])]
            x = r[f"{when}_spread"]
            if x is None or abs(x) < 10 or r["book"] not in BOOKS or not okay(r) or (when == "open" and r["book"] != "DraftKings"):
                continue
            side = "home" if x > 0 else "away"
            d, o = (T[r[k]] for k in (side, "away" if side == "home" else "home"))
            if min(d[0], o[0]) < 5:
                continue
            out.append(bet({**r, "season": s}, "spread", side, when, heavy=bisect_left(shares, d[1] / d[2]) >= 2 * len(shares) / 3))
    return out


def threes() -> None:
    ok = True
    for name, years, when in (("explore 2015-2023, close", range(2015, 2024), "close"), ("holdout 2026-2027, close", (2026, 2027), "close"),
                              ("beside it: 2026-2027, opener", (2026, 2027), "open")):
        R = dogs(years, when)
        print(f"{name}: underdogs of 10+ ({len(R)})")
        s = show("three-heavy", [b for b in R if b["heavy"]])
        show("the others", [b for b in R if not b["heavy"]])
        for y in years:
            show(f"  {y}, three-heavy", [b for b in R if b["season"] == y and b["heavy"]])
        g = ranged([{**b, "sums": {"hw" if b["heavy"] else "ow": b["win"], "hn" if b["heavy"] else "on": 1.0}} for b in R if b["win"] is not None],
                   lambda s: s.get("hw", 0) / max(s.get("hn", 0), 1) - s.get("ow", 0) / max(s.get("on", 0), 1))
        print(f"  three-heavy minus the others: {g[0]:+.1%} [{g[1]:+.1%}, {g[2]:+.1%}]")
        if name.startswith("beside"):
            break
        ok &= s["win"] > .5238 and g[1] > 0
        if not ok:
            return print("FAIL" + ("; the holdout stays closed." if name[0] == "e" else ""))
    print("PASS")


# --- 76 -------------------------------------------------------------------------------------------

def close() -> None:
    from lab.studies import model_edge as ME, shadow_replay as SR
    rule = next(r for r in shadow.RULES if r.id == "edge-luck-total-open")
    minor = {g["game_id"]: g["post_live"] for g in ME.frame()}
    ok, both = True, []
    for name, years in (("check: 2018-2023, consensus", range(2018, 2024)), ("test: 2026-2027, DraftKings", (2026, 2027))):
        R = []
        for g in SR.rows(list(years)):
            if g["close_total"] is None or g.get("et_close") is None or g["book"] not in BOOKS or g["date"] > THROUGH:
                continue
            v = {"line": SR._line(g, "close"), "m": g["em_close"], "t": g["et_close"], "m_eff": g["m_close"], "t_eff": g["t_close"], "minor_post": minor.get(g["game_id"])}
            side = None if v["minor_post"] else rule.pick(v)
            if side:
                R.append(bet(g, "total", side, "close", pick=side))
        print(name)
        s = show("both seasons" if years[0] == 2026 else "all seasons", R)
        for y in years:
            t = show(f"  {y}", [b for b in R if b["season"] == y])
            ok &= years[0] != 2026 or t["roi"] > 0
        for side in ("over", "under"):
            show(f"  {side}s", [b for b in R if b["pick"] == side])
    print("PASS" if ok and s["p"] < .05 else "FAIL")


# --- 77 -------------------------------------------------------------------------------------------

DRAWS = 200
VERSIONS = [(first, k, v) for first in (3, 2) for k, v in (("gap", 1.0), ("gap", 2.0), ("part", 2.0), ("part", 2.5), ("part", 3.0))]


def spots() -> None:
    from lab.studies import honest_opener as HO
    R, by = [r for r in shadow.RULES if r.id in ("edge-luck-spread-open", "edge-luck-total-open")], defaultdict(list)
    base = {"spread": 3.0, "total": 4.0}
    for g, v in HO.views("evening"):
        if g["date"] > THROUGH:
            continue
        for r in R:
            b = HO.grade(g, v, r)
            if b and b["worth"] is not None:
                k, line = ("m", -v["line"]["home_spread"]) if r.market == "spread" else ("t", v["line"]["total"])
                b["gap"], b["part"] = abs(v[k] - line) - base[r.market], abs(v[k] - v[k + "_eff"])
                by[g["season"], g["date"]].append(b)
    orders = {d: [rng.permutation(len(bs)) for _ in range(DRAWS)] for d, bs in by.items()}

    def card(bs, order, version):
        got = []
        for i in order:
            b = bs[i]
            if len(got) == 3:
                break
            if version is None or len(got) + 1 < version[0] or b[version[1]] >= version[2]:
                got.append(b)
        return got

    def table(season, version):
        """[draw, day] sums of worth, profit and bets."""
        ds = [d for d in by if d[0] == season]
        out = np.zeros((3, DRAWS, len(ds)))
        for j, d in enumerate(ds):
            for i, o in enumerate(orders[d]):
                got = card(by[d], o, version)
                out[:, i, j] = sum(b["worth"] for b in got), sum(b["profit"] for b in got), len(got)
        return out

    def against(season, version):
        a, b = table(season, version), live[season]
        pick = rng.integers(0, a.shape[2], (20, DRAWS, a.shape[2]))
        rate = lambda x, j: np.concatenate([np.take_along_axis(x[j], p, 1).sum(1) / np.take_along_axis(x[2], p, 1).sum(1) for p in pick])  # noqa: E731
        diff = rate(a, 0) - rate(b, 0)
        mean = lambda x, j: (x[j].sum(1) / x[2].sum(1)).mean()  # noqa: E731
        return {"n": a[2].sum(1).mean(), "worth": mean(a, 0), "roi": mean(a, 1), "d": mean(a, 0) - mean(b, 0), "lo": np.percentile(diff, 2.5), "hi": np.percentile(diff, 97.5)}

    live = {s: table(s, None) for s in (2026, 2027)}
    line = lambda label, x: print(f"  {label:<36}{x['n']:6.0f} bets  worth {x['worth']:+.2%}  real {x['roi']:+.1%}  worth against the live card {x['d']:+.2%} [{x['lo']:+.2%}, {x['hi']:+.2%}]")  # noqa: E731
    name = lambda v: f"{'spot 3' if v[0] == 3 else 'spots 2 and 3'}: {'gap ' + format(v[2], 'g') + ' over the rule' if v[1] == 'gap' else 'luck part ' + format(v[2], 'g') + '+'}"  # noqa: E731
    print(f"days with more than three qualifying bets: 2026 {sum(len(b) > 3 for d, b in by.items() if d[0] == 2026)}, 2027 {sum(len(b) > 3 for d, b in by.items() if d[0] == 2027)}")
    print("2026, choosing")
    line("the live card", against(2026, None))
    res = {v: against(2026, v) for v in VERSIONS}
    for v, x in res.items():
        line(name(v), x)
    best = max((v for v in VERSIONS if res[v]["n"] >= 90), key=lambda v: res[v]["worth"])
    print(f"chosen: {name(best)}\n2027, that one only")
    line("the live card", against(2027, None))
    x = against(2027, best)
    line(name(best), x)
    print("PASS" if res[best]["lo"] > 0 and x["d"] > 0 else "FAIL")


if __name__ == "__main__":
    {"pace": pace, "threes": threes, "close": close, "spots": spots}[sys.argv[1]]()
