"""Published studies (the Research tab). Owned by the R&D lab.

Studies run over every saved game, not just our picks.

Each study is a plain function over `rows` (one dict per graded game with a
line). Add new hypotheses as new functions and list them in `report()`.
Everything carries its sample size; under ~300 games treat results as noise.
"""
import math
from pathlib import Path

from quant import config as C
from quant.data import snapshots
from quant.model import norm_cdf


def load_rows(snap_dir: Path | None = None) -> list[dict]:
    rows = []
    for f in sorted((snap_dir or C.SNAPSHOTS).glob("*.json")):
        snap = snapshots.read(f)
        for g in snap["games"].values():
            L, res = g.get("lines") or {}, g.get("result")
            if not res or "first" not in L or not g.get("proj"):
                continue
            rows.append({
                "date": snap["date"], "neutral": g["neutral"], "home": g["home"], "away": g["away"],
                "proj_margin": g["proj"]["margin"], "proj_total": g["proj"]["total"],
                "poss": g["proj"]["poss"],
                "first": L["first"], "close": L.get("latest", L["first"]),
                "margin": res["home_score"] - res["away_score"],
                "total": res["home_score"] + res["away_score"],
                "ratings": g["ratings"],
            })
    return rows


def _model_bets(rows: list[dict], market: str) -> list[dict]:
    """For every game: which side the model leans at the first line, and how it did."""
    out = []
    for r in rows:
        f, c = r["first"], r["close"]
        if market == "spread":
            if f.get("home_spread") is None:
                continue
            edge = r["proj_margin"] + f["home_spread"]
            side = "home" if edge > 0 else "away"
            line = f["home_spread"] if side == "home" else -f["home_spread"]
            cl = c.get("home_spread")
            close = None if cl is None else (cl if side == "home" else -cl)
            clv = None if close is None else line - close
            v = (r["margin"] if side == "home" else -r["margin"]) + line
        else:
            if f.get("total") is None:
                continue
            edge = r["proj_total"] - f["total"]
            side = "over" if edge > 0 else "under"
            line, close = f["total"], c.get("total")
            clv = None if close is None else ((close - line) if side == "over" else (line - close))
            v = (r["total"] - line) if side == "over" else (line - r["total"])
        if v == 0:
            continue  # push
        out.append({"edge": abs(edge), "win": v > 0, "clv": clv, "row": r})
    return out


def _rate(xs: list[dict]) -> dict:
    n = len(xs)
    w = sum(x["win"] for x in xs)
    p = w / n if n else None
    clvs = [x["clv"] for x in xs if x["clv"] is not None]
    return {
        "n": n, "win_pct": p,
        "ci": 1.96 * math.sqrt(p * (1 - p) / n) if n else None,
        "clv": sum(clvs) / len(clvs) if clvs else None,
    }


def edge_buckets(rows: list[dict], market: str) -> list[dict]:
    """Does a bigger model-vs-market gap actually win more often? (-110 breakeven = 52.4%)"""
    bets = _model_bets(rows, market)
    edges = [0, 2, 4, 6, 8, 12, 99] if market == "spread" else [0, 3, 6, 9, 12, 18, 99]
    out = []
    for lo, hi in zip(edges, edges[1:]):
        xs = [b for b in bets if lo <= b["edge"] < hi]
        out.append({"bucket": f"{lo}–{hi} pts" if hi < 99 else f"{lo}+ pts", **_rate(xs)})
    return out


def bias(rows: list[dict]) -> dict:
    """Systematic misses: positive = reality came in higher than the model/market."""
    def mean(xs):
        return sum(xs) / len(xs) if xs else None

    def sd(xs):
        if len(xs) < 2:
            return None
        m = mean(xs)
        return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))

    home = [r for r in rows if not r["neutral"]]
    spread_res = [r["margin"] + r["close"]["home_spread"] for r in rows if r["close"].get("home_spread") is not None]
    total_res = [r["total"] - r["close"]["total"] for r in rows if r["close"].get("total") is not None]
    return {
        "n": len(rows),
        "margin_vs_model_home_games": mean([r["margin"] - r["proj_margin"] for r in home]),
        "total_vs_model": mean([r["total"] - r["proj_total"] for r in rows]),
        "spread_sigma_observed": sd(spread_res),
        "total_sigma_observed": sd(total_res),
        "spread_sigma_config": C.SPREAD_SIGMA,
        "total_sigma_config": C.TOTAL_SIGMA,
    }


def fit_weight(rows: list[dict], market: str) -> dict:
    """Max-likelihood MODEL_WEIGHT: how much of the model-vs-market gap is real?"""
    bets = _model_bets(rows, market)
    sigma = C.SPREAD_SIGMA if market == "spread" else C.TOTAL_SIGMA
    if len(bets) < 30:
        return {"n": len(bets), "best": None, "config": C.MODEL_WEIGHT}
    best, best_ll = None, -1e18
    for i in range(0, 101, 5):
        w = i / 100
        ll = 0.0
        for b in bets:
            p = min(max(norm_cdf(w * b["edge"] / sigma), 1e-6), 1 - 1e-6)
            ll += math.log(p if b["win"] else 1 - p)
        if ll > best_ll:
            best, best_ll = w, ll
    return {"n": len(bets), "best": best, "config": C.MODEL_WEIGHT}


def report(rows: list[dict] | None = None) -> dict:
    rows = load_rows() if rows is None else rows
    return {
        "games": len(rows),
        "dates": sorted({r["date"] for r in rows}),
        "spread_buckets": edge_buckets(rows, "spread"),
        "total_buckets": edge_buckets(rows, "total"),
        "bias": bias(rows),
        "weight_spread": fit_weight(rows, "spread"),
        "weight_total": fit_weight(rows, "total"),
    }
