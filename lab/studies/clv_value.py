"""What is the line move worth? Reads a bet's expected profit from the close instead of from the result.

Pre-registered in lab/IDEAS.md; write-up lab/findings/2026-12-22-clv-value.md. Everything above "this
desk" is the same file in every desk.

    python -m lab.studies.clv_value
"""
import math
import random
import statistics as st
from collections import defaultdict
from datetime import datetime

from quant import config as C
from quant.betting import markets, shadow

SIDES = {"spread": ("home", "away"), "total": ("over", "under")}
SHARES = (0.0, 0.25, 0.5, 0.75)


def fair(price, other) -> float:
    """The close's chance for a side, cut taken out."""
    p, q = (1 / (1 + markets.payout(x or C.DEFAULT_PRICE)) for x in (price, other))
    return p / (p + q)


def value(g: dict, market: str, side: str, line: float, price: int | None) -> dict:
    """One bet: real profit, expected profit, and the same side's real result and chance at the close."""
    a, b = SIDES[market]
    close = shadow.side_line(g["close"], market, side)
    p = fair(shadow.side_price(g["close"], side), shadow.side_price(g["close"], b if side == a else a))
    price, cp = price or C.DEFAULT_PRICE, shadow.side_price(g["close"], side) or C.DEFAULT_PRICE
    res, at_close = (markets.grade(market, side, n, g["h_pts"], g["a_pts"]) for n in (line, close))
    pay = lambda r, x: {"W": markets.payout(x), "L": -1.0}.get(r, 0.0)  # noqa: E731
    return {"season": g["season"], "date": g["date"], "real": pay(res, price), "exp": markets.value_at_close(market, side, line, price, close, cp),
            "move": close - line if side == "over" else line - close,
            "close_real": pay(at_close, cp), "close_win": {"W": 1.0, "L": 0.0}.get(at_close), "close_p": p}


def boot(rows: list[dict], f, sims: int = 1000) -> tuple[float, float, float]:
    """(mean of f, its 95% range) with whole days resampled. Rows where f is None are left out."""
    days = defaultdict(lambda: [0.0, 0])
    for r in rows:
        v = f(r)
        if v is not None:
            days[r["date"]][0] += v
            days[r["date"]][1] += 1
    d = list(days.values())
    if len(d) < 2:
        return (float("nan"),) * 3
    rng, out = random.Random(1222), []
    for _ in range(sims):
        s, n = map(sum, zip(*rng.choices(d, k=len(d))))
        out.append(s / n)
    out.sort()
    return sum(x for x, _ in d) / sum(n for _, n in d), out[int(.025 * sims)], out[int(.975 * sims)]


def pct(t) -> str:
    return f"{t[0]:+6.1%} [{t[1]:+6.1%},{t[2]:+6.1%}]"


def validity(games: list[dict]) -> None:
    print("\n1. IS THE CLOSE FAIR AFTER A MOVE? The side each line moved toward, every game")
    print(f"{'':<26}{'n':>6}   {'at the close: won minus odds':<28}{'opener, real':<27}{'opener, expected':<27}real minus expected")
    for market in SIDES:
        rows = []
        for g in games:
            for side in SIDES[market]:
                o, c = (shadow.side_line(g[w], market, side) for w in ("open", "close"))
                if o is not None and c is not None and (c - o if side == "over" else o - c) > 0:
                    rows.append(value(g, market, side, o, shadow.side_price(g["open"], side)))
        for name, lo, hi in (("all moves", 0, 99), ("1 point", 1, 1), ("2 points", 2, 2), ("3 and up", 3, 99)):
            b = [r for r in rows if lo <= r["move"] <= hi]
            cw, d = boot(b, lambda r: None if r["close_win"] is None else r["close_win"] - r["close_p"]), boot(b, lambda r: r["real"] - r["exp"])
            verdict = "" if name != "all moves" else "  PASS" if all(t[1] <= 0 <= t[2] for t in (cw, d)) else "  FAIL"
            print(f"  {market + ', ' + name:<24}{len(b):>6}   {pct(cw):<28}{pct(boot(b, lambda r: r['real'])):<27}{pct(boot(b, lambda r: r['exp'])):<27}{pct(d)}{verdict}")


def rules(by_rule: dict[str, list[dict]]) -> None:
    print("\n2. EACH OPENER RULE, evening information")
    print(f"{'':<26}{'n':>6}  {'move':>6}  {'expected ROI':<26}{'2026':<26}{'2027':<26}{'real ROI':<26}same side at the close")
    for rid, b in by_rule.items():
        if not b:
            continue
        s = {y: boot([r for r in b if r["season"] == y], lambda r: r["exp"]) for y in (2026, 2027)}
        ok = all(t[1] > 0 for t in s.values())
        print(f"  {rid:<24}{len(b):>6}  {st.mean(r['move'] for r in b):+6.2f}  {pct(boot(b, lambda r: r['exp'])):<26}{pct(s[2026]):<26}{pct(s[2027]):<26}"
              f"{pct(boot(b, lambda r: r['real'])):<26}{pct(boot(b, lambda r: r['close_real']))}{'  PAYS' if ok else ''}")
    every = [r for b in by_rule.values() for r in b]
    print(f"  spread of one bet's profit: real {st.pstdev(r['real'] for r in every):.2f}u, expected {st.pstdev(r['exp'] for r in every):.3f}u")


def lateness(by_share: dict[tuple, list[dict]]) -> None:
    print("\n3. HOW LATE CAN YOU BE? The rule re-fired at a line part of the way to the close")
    for (rid, share), b in by_share.items():
        if b:
            print(f"  {rid:<24}{share:>4.0%} of the move {len(b):>5}  expected {pct(boot(b, lambda r: r['exp']))}   real {pct(boot(b, lambda r: r['real']))}")


def snapped(o: dict, c: dict, share: float) -> dict:
    """The line `share` of the way from the open to the close, on DraftKings' half points: the open's
    or the close's price when it is still (or already) that number, else none (graded at -110)."""
    out = {}
    for k, prices in (("home_spread", ("home_price", "away_price")), ("total", ("over_price", "under_price"))):
        if o[k] is None or c[k] is None:
            out.update({x: (o if c[k] is None else c)[x] for x in (k, *prices)})
            continue
        x = math.floor(o[k] + share * (c[k] - o[k])) + .5 if share else o[k]
        src = o if x == o[k] else c if x == c[k] else {}
        out.update({k: x, **{q: src.get(q) for q in prices}})
    return out


def pace(seasons_games: list[dict]) -> None:
    """From our own quotes: the share of the open-to-close move done N minutes after the first quote."""
    stamp = lambda q: datetime.fromisoformat(q["at"].replace("Z", "+00:00"))  # noqa: E731
    print("\n5. HOW FAST IT GOES (our quotes, games first seen the evening before)")
    for k in ("home_spread", "total"):
        done, whole, n = defaultdict(float), 0.0, 0
        for g in seasons_games:
            h = [q for q in (g.get("lines") or {}).get("history") or [] if q.get(k) is not None]
            if len(h) < 2 or not g.get("result") or stamp(h[0]).date().isoformat() >= g["date"] and stamp(h[0]).hour > 9:
                continue
            a, z = h[0][k], h[-1][k]
            if a == z:
                continue
            n, whole = n + 1, whole + abs(z - a)
            for m in (15, 30, 60, 120, 360, 720):
                then = [q for q in h if (stamp(q) - stamp(h[0])).total_seconds() <= 60 * m][-1][k]
                done[m] += (then - a) * (1 if z > a else -1)
        if n:
            print(f"  {k:<12}{n:>4} games that moved: " + "  ".join(f"{m} min {v / whole:.0%}" for m, v in done.items()))


def old_closes(bets: dict[str, list[dict]]) -> None:
    print("\n4. MODEL-FREE OPENER RULES AT THE CONSENSUS CLOSE, before 2026, -110 (needs 52.38%)")
    for rid, b in bets.items():
        w, l = (sum(x["result"] == r for x in b) for r in "WL")
        if w + l:
            p, h = w / (w + l), 1.96 * math.sqrt(.25 / (w + l))
            print(f"  {rid:<24}{w + l:>6} bets  {p:.1%} [{p - h:.1%}, {p + h:.1%}]  ROI {(w * 100 / 110 - l) / (w + l):+.1%}")


def width(residuals: dict[str, list[float]]) -> None:
    """Checks config.RESULT_SD."""
    sd = {m: math.sqrt(st.mean(x * x for x in v)) for m, v in residuals.items()}
    print("width of results around the close, before 2026: " + ", ".join(f"{m} {sd[m]:.2f} (n={len(v)})" for m, v in residuals.items()) + f"; config {C.RESULT_SD}")


# --- this desk: where the games, projections and rules come from ---------------------------------

def games() -> tuple[list[dict], dict[str, list[float]]]:
    from lab.studies import shadow_replay as SR
    old = SR.load(SR.HISTORY["spread"])
    res = {"spread": [g["h_pts"] - g["a_pts"] + g["close_spread"] for g in old if g["close_spread"] is not None],
           "total": [g["h_pts"] + g["a_pts"] - g["close_total"] for g in old if g["season"] >= 2018 and g["close_total"] is not None]}
    return [{**g, "open": SR._line(g, "open"), "close": SR._line(g, "close")} for g in SR.rows()], res


def main() -> None:
    from lab.studies import honest_opener as HO, shadow_replay as SR
    gs, res = games()
    width(res)
    validity(gs)
    R = [r for r in shadow.RULES if r.entry == "open"]
    by_rule, by_share = {r.id: [] for r in R}, {(r.id, s): [] for r in R if r.id in SR.MODEL_RULES for s in SHARES}
    for g, v in HO.views("evening"):
        g = {**g, "open": SR._line(g, "open"), "close": SR._line(g, "close")}
        for share in SHARES:
            line = snapped(g["open"], g["close"], share) if share else v["line"]
            for r in R:
                if share and r.id not in SR.MODEL_RULES:
                    continue
                side = shadow.fire(r, {**v, "line": line})
                if side is None or shadow.side_line(g["close"], r.market, side) is None:
                    continue
                b = value(g, r.market, side, shadow.side_line(line, r.market, side), shadow.side_price(line, side))
                if not share:
                    by_rule[r.id].append(b)
                if (r.id, share) in by_share:
                    by_share[(r.id, share)].append(b)
    rules(by_rule)
    lateness(dict(sorted(by_share.items())))
    from dataclasses import replace
    free = [replace(r, entry="close") for r in R if r.id not in SR.MODEL_RULES]
    old = {r.id: [] for r in free}
    for m, seasons in SR.HISTORY.items():
        for b in SR.replay(seasons, [r for r in free if r.market == m], projection=None):
            old[b["rule"]].append(b)
    old_closes(old)
    pace(snapshot_games())


def snapshot_games() -> list[dict]:
    import json
    return [{**g, "date": f.stem} for f in sorted(C.SNAPSHOTS.glob("*.json")) for g in json.loads(f.read_text())["games"].values()]


if __name__ == "__main__":
    main()
