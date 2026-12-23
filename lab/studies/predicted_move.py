"""Bet the line move we predict, only when it is worth more than DraftKings' cut.

Pre-registered in lab/IDEAS.md ("Bet the predicted move"). Ridge regression of the open-to-close
move on what is known the evening before, refit every day on earlier days, then valued at the
opener's real number and price (markets.value_at_close). Everything above `games` is the same in
both desks.

    python -m lab.studies.predicted_move
"""
import statistics as st
from collections import defaultdict
from datetime import date, timedelta

import numpy as np

from lab.studies.clv_value import SIDES, boot, pct, value
from quant import config as C
from quant.betting import markets, shadow

ALPHA, BURN, CUTS = 50.0, 400, (0.0, .01, .02, .03)
KEY = {"spread": "home_spread", "total": "total"}


def lean(line: dict, market: str) -> float:
    """How much more DraftKings charges for home / over than for the other side."""
    a, b = (line.get(f"{s}_price") for s in SIDES[market])
    return markets.implied(a) - markets.implied(b) if a and b else 0.0


def moved(g: dict, market: str) -> float | None:
    """Points from open to close, toward home / over."""
    o, c = g["open"].get(KEY[market]), g["close"].get(KEY[market])
    return None if o is None or c is None else (o - c if market == "spread" else c - o)


def inputs(g: dict, market: str) -> np.ndarray | None:
    """`g["gaps"][market]`: the model's gap to the opener toward home / over, in parts (efficiency first).
    `g["extra"][market]`: inputs another study adds; they don't count toward the guardrails."""
    parts = g["gaps"].get(market)
    if parts is None or g["open"].get(KEY[market]) is None:
        return None
    parts = (*parts, *g.get("extra", {}).get(market, ()))
    late = float(int(g["date"][5:7]) <= 6)
    return np.array([*parts, *(late * p for p in parts), lean(g["open"], market), g["open"][KEY[market]]])


def ridge(X: np.ndarray, y: np.ndarray):
    mu, sd = X.mean(0), X.std(0)
    sd[sd < 1e-9] = 1.0
    Z = (X - mu) / sd
    b = np.linalg.solve(Z.T @ Z + ALPHA * np.eye(Z.shape[1]), Z.T @ (y - y.mean()))
    return lambda x: float(y.mean() + (x - mu) / sd @ b), b / sd


def allowed(g: dict, market: str) -> bool:
    """The desk's guardrails: a bigger gap than these is missing news, not value."""
    return (not g.get("skip") and abs(sum(g["gaps"][market])) <= C.MAX_RAW_EDGE[market]
            and not (market == "spread" and abs(g["open"]["home_spread"]) > C.MAX_ABS_SPREAD))


def predict(games: list[dict], market: str) -> tuple[list[dict], np.ndarray]:
    """Each game's better side at the opener with the profit we predict for it, walk-forward."""
    rows = [(g, x, moved(g, market)) for g in games if (x := inputs(g, market)) is not None]
    out, i, b = [], 0, None
    days = defaultdict(list)
    for r in rows:
        days[r[0]["date"]].append(r)
    X, y = [], []
    past = sorted(days)
    for d in past:
        cut = (date.fromisoformat(d) - timedelta(days=1)).isoformat()  # the opener posts the evening before
        while past[i] < cut:
            for g, x, m in days[past[i]]:
                if m is not None:
                    X.append(x)
                    y.append(m)
            i += 1
        if len(y) < BURN:
            continue
        f, b = ridge(np.array(X), np.array(y))
        for g, x, _ in days[d]:
            if not allowed(g, market):
                continue
            m = f(x)
            best = None
            for side in SIDES[market]:
                n = shadow.side_line(g["open"], market, side)
                p = shadow.side_price(g["open"], side) or C.DEFAULT_PRICE
                toward = m if side in ("home", "over") else -m
                close = n + toward if side == "over" else n - toward
                w = markets.value_at_close(market, side, n, p, close, C.DEFAULT_PRICE)
                if best is None or w > best["pred"]:
                    best = {"side": side, "line": n, "price": p, "pred": w, "toward": toward}
            v = value(g, market, best["side"], best["line"], best["price"])
            if v:
                out.append({**v, **best, "game_id": g["game_id"]})
    return out, b


def weekly(bs: list[dict], season=None) -> float:
    """Expected units a week, over the weeks from the first to the last bet of each season."""
    total = weeks = 0.0
    for s in {b["season"] for b in bs}:
        if season in (None, s):
            d = [date.fromisoformat(b["date"]) for b in bs if b["season"] == s]
            weeks += ((max(d) - min(d)).days + 1) / 7
            total += sum(b["exp"] for b in bs if b["season"] == s)
    return total / weeks if weeks else 0.0


def line(label: str, bs: list[dict]) -> None:
    if not bs:
        return print(f"  {label:<34}     0")
    y = {s: [b for b in bs if b["season"] == s] for s in (2026, 2027)}
    cells = "".join(f"{pct(boot(v, lambda r: r['exp'])) if len(v) > 9 else 'too few':<26}" for v in y.values())
    ok = all(len(v) > 9 and boot(v, lambda r: r["exp"])[1] > 0 for v in y.values())
    print(f"  {label:<34}{len(bs):>6} ({len(y[2026])}/{len(y[2027])})  {pct(boot(bs, lambda r: r['exp'])):<26}{cells}"
          f"{pct(boot(bs, lambda r: r['real'])):<26}{weekly(bs):+.2f}u{'  PAYS' if ok else ''}")


def union(bets: list[dict]) -> list[dict]:
    """One bet a game; a game two rules disagree on is skipped."""
    by = defaultdict(list)
    for b in bets:
        by[b["game_id"]].append(b)
    return [v[0] for v in by.values() if len({b["side"] for b in v}) == 1]


def report(games: list[dict], today: dict[str, list[dict]], names: dict[str, list[str]]) -> None:
    """`today`: the desk's current opener rules' bets, by rule id."""
    games = sorted(games, key=lambda g: (g["date"], g["game_id"]))
    by = {g["game_id"]: g for g in games}
    for market in SIDES:
        P, b = predict(games, market)
        first = min(p["date"] for p in P)
        print(f"\n{market.upper()}S from {first}: {len(P)} games predicted, "
              f"{'close passed' if market in C.WORTH_FAIR else 'close FAILED (rough guide)'}")
        mv = [p["move"] if p["move"] is not None else 0 for p in P]
        print(f"  correlation of predicted and real move toward our side: {np.corrcoef([p['toward'] for p in P], mv)[0, 1]:+.3f}")
        print("  last fit, points of move per unit: " + "  ".join(f"{n} {v:+.3f}" for n, v in zip(
            [*names[market], *(f"{n} from Jan" for n in names[market]), "price lean", "line"], b)))
        print(f"  {'':<34}{'n':>6} (2026/27)  {'expected ROI':<26}{'2026':<26}{'2027':<26}{'real ROI':<26}expected a week")
        for cut in CUTS:
            line(f"predicted worth > {cut:.0%}" + ("  MAIN" if not cut else ""), [p for p in P if p["pred"] > cut])
        now = [{**value(by[x["game_id"]], market, x["side"], x["line"], x["price"]), "side": x["side"], "game_id": x["game_id"], "rule": r}
               for r, bs in today.items() for x in bs if x["market"] == market and x["game_id"] in by and x["date"] >= first and x["clv"] is not None]
        for r in today:
            line(r, [x for x in now if x["rule"] == r]) if any(x["rule"] == r for x in now) else None
        line("those rules together", union(now))
        main = {p["game_id"] for p in P if p["pred"] > 0}
        line("those rules, not in MAIN", [x for x in union(now) if x["game_id"] not in main])
        have = {x["game_id"] for x in union(now)}
        line("MAIN, not in those rules", [p for p in P if p["pred"] > 0 and p["game_id"] not in have])


# --- this desk -----------------------------------------------------------------

def games() -> tuple[list[dict], dict[str, list[dict]]]:
    from lab.studies import honest_opener as HO, shadow_replay as SR
    out, bets = [], defaultdict(list)
    R = [r for r in shadow.RULES if r.entry == "open" and r.id in SR.MODEL_RULES]
    for g, v in HO.views("evening"):
        for r in R:
            b = HO.grade(g, v, r)
            if b:
                bets[r.id].append(b)
        gaps, o = {}, v["line"]
        if None not in (v["m"], v["m_eff"], o["home_spread"]):
            gaps["spread"] = (v["m_eff"] + o["home_spread"], v["m"] - v["m_eff"])
        if None not in (v["t"], v["t_eff"], o["total"]):
            gaps["total"] = (v["t_eff"] - o["total"], v["t"] - v["t_eff"])
        out.append({"season": g["season"], "date": g["date"], "game_id": g["game_id"], "h_pts": g["h_pts"], "a_pts": g["a_pts"],
                    "open": o, "close": SR._line(g, "close"), "gaps": gaps, "skip": v["minor_post"]})
    return out, bets


def main() -> None:
    parts = ["efficiency gap", "edge model's own part"]
    report(*games(), {"spread": parts, "total": parts})


if __name__ == "__main__":
    main()
