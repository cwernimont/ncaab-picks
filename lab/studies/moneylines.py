"""Moneylines: the same bet at a better price? Pre-registered in lab/IDEAS.md (2026-12-23, #47).

    python -m lab.studies.moneylines fetch    # opening and closing moneylines from ESPN, kept in lab/out/
    python -m lab.studies.moneylines          # the yardstick check, then tests A and B
    python -m lab.studies.moneylines even     # the same with the cut split evenly (a check made after the first run)
"""
import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import NormalDist

import numpy as np

from quant import config as C
from quant.betting import markets
from quant.data import espn, gamelog, net

CACHE = Path(__file__).resolve().parents[1] / "out" / "moneylines.json"
SEASONS, THROUGH = (2026, 2027), "2026-12-21"
KEYS = ("home_ml_open", "away_ml_open", "home_ml", "away_ml")
PRICED = 500        # only sides from -500 to +500 at the opener
CURVE_EDGE = 0.02   # test B bets a moneyline worth this much by its own spread
N = NormalDist()


def fetch(workers: int = 8) -> None:
    """Every DraftKings game's four moneylines. Safe to stop and rerun: it only asks for what's missing."""
    net.UA = "Python-urllib/3"  # a one-off pull says nothing about who is asking
    have = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    todo = [r["game_id"] for s in SEASONS for r in gamelog.load(s)
            if r["book"] == "DraftKings" and r["date"] <= THROUGH and r["game_id"] not in have]

    def one(gid):
        try:
            ln = espn.parse_lines(json.loads(net.get(espn.SUMMARY.format(id=gid), retries=2, timeout=15)).get("pickcenter"))
        except (RuntimeError, ValueError):
            return gid, None
        return gid, [getattr(ln, k) for k in KEYS] if ln and ln.book == "DraftKings" else []
    failed = 0
    with ThreadPoolExecutor(workers) as pool:
        for i, (gid, v) in enumerate(pool.map(one, todo), 1):
            if v is None:
                failed += 1
            else:
                have[gid] = v
            if i % 500 == 0 or i == len(todo):
                CACHE.write_text(json.dumps(have))
                print(f"{i} of {len(todo)}, {failed} failed", flush=True)


EVEN = False  # `even`: take the cut from both sides alike, the kindest method to underdogs (added after the first run)


def fair(price: int, other: int) -> float:
    """The chance a price implies once the cut is out, by the power method: both implied chances
    raised to the power that makes them add to one, which takes more from the longshot."""
    a, b = markets.implied(price), markets.implied(other)
    if EVEN:
        return a / (a + b)
    lo, hi = 0.5, 3.0
    for _ in range(50):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if a ** k + b ** k > 1 else (lo, k)
    return a ** lo


def worth(p: float, price: int) -> float:
    """Expected profit per unit at `price` for a side that wins with chance p (no pushes: overtime)."""
    return p * markets.payout(price) - (1 - p)


def games() -> dict[str, dict]:
    """{game_id: the replay's game, its four moneylines, and each side's fair closing chance}."""
    from lab.studies import shadow_replay as SR
    ml, out = json.loads(CACHE.read_text()), {}
    for g in SR.rows(SEASONS):
        v = ml.get(g["game_id"])
        if not v or None in v or g["date"] > THROUGH:
            continue
        ho, ao, hc, ac = v
        out[g["game_id"]] = {**g, "open": {"home": ho, "away": ao}, "close": {"home": hc, "away": ac},
                             "p0": {"home": fair(ho, ao), "away": fair(ao, ho)}, "p1": {"home": fair(hc, ac), "away": fair(ac, hc)}}
    return out


def side(g: dict, s: str) -> dict:
    """One side bet on the opening moneyline: what it was worth at the close, and what it paid."""
    won = (g["h_pts"] > g["a_pts"]) == (s == "home")
    price = g["open"][s]
    return {"season": g["season"], "date": g["date"], "price": price, "won": won, "p": g["p1"][s], "worth": worth(g["p1"][s], price),
            "real": markets.payout(price) if won else -1.0, "miss": won - g["p1"][s], "move": g["p1"][s] - g["p0"][s]}


def center(spread: float, home_price, away_price) -> float:
    """The home margin a spread and its two prices point to."""
    a, b = (markets.implied(x or C.DEFAULT_PRICE) for x in (home_price, away_price))
    return -spread + C.RESULT_SD["spread"] * N.inv_cdf(a / (a + b))


def curve(G) -> tuple:
    """Win chance (as a z-score) from the margin a spread points to, fit on 2026's closing pairs."""
    m = np.array([[center(g["close_spread"], g["close_home_price"], g["close_away_price"]), N.inv_cdf(g["p1"]["home"])]
                  for g in G.values() if g["season"] == 2026 and g["close_spread"] is not None])
    X = np.column_stack([m[:, 0], m[:, 0] * np.abs(m[:, 0])])
    b, *_ = np.linalg.lstsq(X, m[:, 1], rcond=None)
    off = np.array([N.cdf(z) for z in X @ b]) - np.array([N.cdf(z) for z in m[:, 1]])
    print(f"  curve on {len(m)} closing pairs of 2026: misses the moneyline's chance by {np.mean(np.abs(off)):.2%} on average")
    return tuple(b)


def report(label: str, rows: list[dict], f) -> None:
    from lab.studies.clv_value import boot, pct
    cells = [f"{len(R):>5} {pct(boot(R, f)):<26}" if len(R) > 1 else f"{len(R):>5} {'':<26}"
             for R in ([r for r in rows if r["season"] == 2026], [r for r in rows if r["season"] == 2027], rows)]
    print(f"  {label:<44}" + " ".join(cells))


def even() -> None:
    global EVEN
    EVEN = True
    main()


def main() -> None:
    from lab.studies import honest_opener as HO
    G = games()
    n = sum(1 for g in G.values() for s in ("home", "away") if abs(g["open"][s]) <= PRICED)
    cut = lambda k: np.mean([markets.implied(g[k]["home"]) + markets.implied(g[k]["away"]) - 1 for g in G.values()])  # noqa: E731
    print(f"{len(G)} games with all four moneylines; {n} sides priced -{PRICED} to +{PRICED}. The two prices add to {1 + cut('open'):.1%} at the open, {1 + cut('close'):.1%} at the close")
    print(f"{'':<46}{'2026':<32} {'2027':<32} both")
    sides = [side(g, s) for g in G.values() for s in ("home", "away") if abs(g["open"][s]) <= PRICED]
    up = [r for r in sides if r["move"] > 0]
    print("Yardstick: the side whose moneyline shortened, wins minus the close's chance")
    report("all", up, lambda r: r["miss"])
    report("favorites at the open", [r for r in up if r["price"] < 0], lambda r: r["miss"])
    report("underdogs at the open", [r for r in up if r["price"] > 0], lambda r: r["miss"])
    print("Every side, wins minus the close's chance")
    for lo, hi, name in ((0, .25, "under 25%"), (.25, .4, "25-40%"), (.4, .5, "40-50%"), (.5, .6, "50-60%"), (.6, .75, "60-75%"), (.75, 1, "over 75%")):
        report(f"close says {name}", [r for r in sides if lo <= r["p"] < hi], lambda r: r["miss"])
    e = [-(np.log(g["p1"]["home"] if g["h_pts"] > g["a_pts"] else g["p1"]["away"])) for g in G.values()]
    print(f"  log loss of the close, all {len(e)} games: {np.mean(e):.5f}")
    print("Any opening moneyline, worth at the close")
    report("favorites", [r for r in sides if r["price"] < 0], lambda r: r["worth"])
    report("underdogs", [r for r in sides if r["price"] > 0], lambda r: r["worth"])

    print("Test A: each rule's bets, as a spread and as a moneyline")
    rules = [r for r in HO.rules() if r.market == "spread"]
    by = defaultdict(list)
    for b in HO.open_bets(rules):
        g = G.get(b["game_id"])
        if g and b["worth"] is not None and abs(g["open"][b["side"]]) <= PRICED:
            by[b["rule"]].append({**side(g, b["side"]), "spread": b["worth"], "spread_real": b["profit"]})
    for r in sorted(rules, key=lambda r: r.id not in ("edge-luck-spread-open", "edge-spread-open")):
        R = by[r.id]
        report(f"{r.id}: spread", R, lambda r: r["spread"])
        report("   moneyline", R, lambda r: r["worth"])
        report("   moneyline minus spread", R, lambda r: r["worth"] - r["spread"])
        report("   real, spread", R, lambda r: r["spread_real"])
        report("   real, moneyline", R, lambda r: r["real"])
        if R:
            print(f"      underdogs {sum(r['price'] > 0 for r in R)} of {len(R)}; moneylines won {sum(r['won'] for r in R)}, close expected {sum(r['p'] for r in R):.1f}")

    print("Test B: opening moneylines their own spread calls 2%+ too long")
    b, picks = curve(G), []
    for g in G.values():
        if g["open_spread"] is None:
            continue
        m = center(g["open_spread"], g["open_home_price"], g["open_away_price"])
        home = N.cdf(b[0] * m + b[1] * m * abs(m))
        for s, p in (("home", home), ("away", 1 - home)):
            if abs(g["open"][s]) <= PRICED and worth(p, g["open"][s]) >= CURVE_EDGE:
                picks.append(side(g, s))
    report("worth", picks, lambda r: r["worth"])
    report("real", picks, lambda r: r["real"])
    report("won minus the close's chance", picks, lambda r: r["miss"])


if __name__ == "__main__":
    {"fetch": fetch, "even": even}.get((sys.argv[1:] or [""])[0], main)()
