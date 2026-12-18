"""Replay whole seasons through the live model and betting desk.

For every day: rate all teams from the games before it (quant.data.ratings), build
that day's snapshot as production would, run the real quant.model.annotate (slate
calibration included) and quant.betting.picker.select with today's settings,
then grade the picks against the final scores. Lines come from ESPN's record of
DraftKings' opening and closing numbers (stored in the game log).

    python -m lab.studies.betting_backtest            # 2026 (explore) and 2027 to date (holdout)
    python -m lab.studies.betting_backtest --line close
    python -m lab.studies.betting_backtest --seasons 2016 2017 2018   # any seasons with lines

Daily ratings come from lab.studies.model_daily (warm-started, seasons in parallel,
cached in lab/out/daily). Variants that rewrite box scores (damp, ft44) rate day by day.

--line open  (default) bets the opening number, closer to what a morning run sees,
             and measures closing-line value: did the market move our way?
--line close bets the closing number: the hardest test, no stale lines.

Also prints how often the model's side covers at the close by size of edge, for
every game, not just the ones we'd bet: the clearest read on whether there's signal.
"""
import argparse
import statistics as st
from dataclasses import asdict
from multiprocessing import Pool
from unittest.mock import patch

from lab.studies import model_daily
from quant import config as C
from quant.betting import markets, picker
from quant.data import gamelog, ratings as rt
from quant.model import annotate, calibrated

_ROWS: dict[int, list[dict]] = {}


def damp(row):
    """Halve the portion of a margin beyond 20 while preserving total points."""
    gap = row["h_pts"] - row["a_pts"]
    shift = (gap - max(-20, min(20, gap))) / 4
    return dict(row, h_pts=row["h_pts"] - shift, a_pts=row["a_pts"] + shift)


def _rate(job: tuple[int, str, str, float]) -> tuple[str, dict]:
    season, day, variant, hca = job
    if season not in _ROWS:
        _ROWS[season] = gamelog.load(season)
    from datetime import date
    rows = _ROWS[season]
    # Worker-local experiments. Keep live settings and raw box scores intact.
    if variant == "damp":
        rows = [damp(r) for r in rows]
    base = rt.possessions
    def possessions(r, side):
        return base(r, side) - (0.035 * r[f"{side}_fta"] if variant == "ft44" else 0)

    with patch.object(C, "HCA_EFF", hca), \
         patch.object(C, "PRIOR_GAMES", 2 if variant == "short" else C.PRIOR_GAMES), \
         patch.object(C, "RECENCY", (14, 42, .5) if variant == "recent" else C.RECENCY), \
         patch.object(rt, "possessions", possessions):
        prof = rt.compute(rows, date.fromisoformat(day), rt.load_prior(season))
    keys = rt.Rating.__dataclass_fields__
    return day, {t: {k: p[k] for k in keys} for t, p in prof.items()}


def _line(r: dict, when: str) -> dict:
    return {"home_spread": r[f"{when}_spread"], "home_price": r[f"{when}_home_price"],
            "away_price": r[f"{when}_away_price"], "total": r[f"{when}_total"],
            "over_price": r[f"{when}_over_price"], "under_price": r[f"{when}_under_price"]}


def _side_line(r: dict, market: str, side: str, when: str) -> float | None:
    if market == "total":
        return r[f"{when}_total"]
    hs = r[f"{when}_spread"]
    return None if hs is None else hs if side == "home" else -hs


def replay(season: int, when: str, start: str | None = None, variant="base",
           rated: dict | None = None) -> tuple[list[dict], list[dict]]:
    """`rated`: model_daily.season_days output, for the variants that only change settings."""
    rows = gamelog.load(season)
    days = sorted({r["date"] for r in rows})
    if not days:
        return [], []
    first = days[min(len(days) - 1, 14)]  # two weeks in: every team has played
    days = [d for d in days if d >= first and (not start or d >= start)]
    if not days:
        return [], []
    if variant in ("damp", "ft44"):  # box scores rewritten: rate each day from scratch
        with Pool(min(4, len(days))) as pool:
            rated = {d: {t: model_daily.rating(t, (v["adjoe"], v["adjde"], v["adjt"], 0, v["conf"], v["rank"],
                                                   v["record"], v["barthag"])) for t, v in R.items()}
                     for d, R in pool.map(_rate, [(season, d, variant, C.HCA_EFF) for d in days])}
    else:
        with patch.object(C, "PRIOR_GAMES", 2 if variant == "short" else C.PRIOR_GAMES), \
             patch.object(C, "RECENCY", (14, 42, .5) if variant == "recent" else C.RECENCY):
            daily = rated or model_daily.season_days(season)
        rated = {d: {t: model_daily.rating(t, v) for t, v in daily[d].items()} for d in days}
    bets, sides = [], []
    by_id = {r["game_id"]: r for r in rows}
    for d in days:
        R = rated[d]
        snap = {"date": d, "league": asdict(rt.league(R)), "games": {}}
        for r in (x for x in rows if x["date"] == d):
            if r["home"] not in R or r["away"] not in R:
                continue
            snap["games"][r["game_id"]] = {
                "id": r["game_id"], "tipoff": d, "neutral": r["neutral"], "home": r["home"], "away": r["away"],
                "ratings": {"home": R[r["home"]].to_dict(), "away": R[r["away"]].to_dict()},
                "status": "STATUS_SCHEDULED", "lines": {"book": r["book"], "latest": _line(r, when)}}
        if not snap["games"]:
            continue
        annotate(snap)
        cal = snap["calibration"]
        # Every game: does the calibrated model's side cover the close?
        for gid, rec in snap["games"].items():
            r, p = by_id[gid], calibrated(rec, cal)
            margin, total = r["h_pts"] - r["a_pts"], r["h_pts"] + r["a_pts"]
            if r["close_spread"] is not None:
                sides.append({"market": "acc_spread", "model": p.margin, "market_line": -r["close_spread"], "actual": margin})
            if r["close_total"] is not None:
                sides.append({"market": "acc_total", "model": p.total, "market_line": r["close_total"], "actual": total})
            if r["close_spread"] is not None:
                edge = p.margin + r["close_spread"]
                res = margin + r["close_spread"]
                if res and edge:
                    sides.append({"market": "spread", "edge": abs(edge), "won": (edge > 0) == (res > 0)})
            if r["close_total"] is not None:
                edge, res = p.total - r["close_total"], total - r["close_total"]
                if res and edge:
                    sides.append({"market": "total", "edge": abs(edge), "won": (edge > 0) == (res > 0)})
        for pk in picker.select(snap, []):
            r = by_id[pk.game_id]
            result = markets.grade(pk.market, pk.side, pk.line, r["h_pts"], r["a_pts"])
            profit = pk.units * markets.payout(pk.price) if result == "W" else -pk.units if result == "L" else 0.0
            close = _side_line(r, pk.market, pk.side, "close")
            clv = None
            if when == "open" and close is not None:
                clv = (close - pk.line) if pk.side == "over" else (pk.line - close) if pk.side == "under" \
                    else (pk.line - close)
            bets.append({"date": d, "market": pk.market, "side": pk.side, "units": pk.units, "ev": pk.ev,
                         "result": result, "profit": profit, "clv": clv})
    return bets, sides


def report(label: str, bets: list[dict]) -> None:
    for market in ("all", "spread", "total"):
        b = [x for x in bets if market == "all" or x["market"] == market]
        if not b:
            continue
        w = sum(x["result"] == "W" for x in b)
        l = sum(x["result"] == "L" for x in b)
        risked = sum(x["units"] for x in b)
        profit = sum(x["profit"] for x in b)
        clv = [x["clv"] for x in b if x["clv"] is not None]
        ci = 1.96 * (0.25 / max(w + l, 1)) ** 0.5
        line = (f"  {label:<10} {market:<6} {len(b):>4} bets  {w}-{l}-{len(b) - w - l}  "
                f"win {w / max(w + l, 1):.1%} ±{ci:.1%}  {profit:+7.1f}u on {risked:.0f}u risked  "
                f"ROI {profit / risked:+.1%}")
        if clv:
            line += f"  CLV {st.mean(clv):+.2f} pts, beat close {sum(c > 0 for c in clv) / len(clv):.0%}"
        print(line)


def sides_report(label: str, sides: list[dict]) -> None:
    for market in ("spread", "total"):
        s = [x for x in sides if x["market"] == market]
        cells = []
        for lo, hi in ((0, 2), (2, 4), (4, 6), (6, 99)):
            b = [x for x in s if lo <= x["edge"] < hi]
            if b:
                cells.append(f"{lo}-{hi if hi < 99 else '+'}: {sum(x['won'] for x in b) / len(b):.1%} (n={len(b)})")
        print(f"  {label:<10} {market:<6} model side vs close by edge  " + "   ".join(cells))


def accuracy_report(label: str, sides: list[dict]) -> None:
    """Model vs closing line vs what happened. The best-blend weight is the share of
    any model-vs-market gap that turned out real (what MODEL_WEIGHT should be)."""
    for market in ("spread", "total"):
        s = [x for x in sides if x["market"] == f"acc_{market}"]
        if not s:
            continue
        mae = lambda f: st.mean(abs(f(x) - x["actual"]) for x in s)
        gap = [x["model"] - x["market_line"] for x in s]
        res = [x["actual"] - x["market_line"] for x in s]
        w = sum(g * r for g, r in zip(gap, res)) / sum(g * g for g in gap)
        print(f"  {label:<10} {market:<6} n={len(s)}  closing line misses by {mae(lambda x: x['market_line']):.2f}, "
              f"model by {mae(lambda x: x['model']):.2f}; model vs close avg gap {st.mean(abs(g) for g in gap):.2f}, "
              f"bias {st.mean(gap):+.2f}; best blend puts {w:.0%} on the model")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--line", choices=["open", "close"], default="open")
    ap.add_argument("--seasons", type=int, nargs="+", default=[2026, 2027])
    ap.add_argument("--variant", choices=["base", "short", "recent", "ft44", "damp", "jan", "hca"], default="base")
    a = ap.parse_args()
    print(f"Offline simulation only, variant={a.variant}. Live pause unchanged.")
    print(f"Betting backtest, current settings, betting the {a.line}. Break-even at -110 is 52.4%.")
    allb = []
    with patch.object(C, "HCA_EFF", C.HCA_EFF * .9 if a.variant == "hca" else C.HCA_EFF), \
         patch.object(C, "PRIOR_GAMES", 2 if a.variant == "short" else C.PRIOR_GAMES), \
         patch.object(C, "RECENCY", (14, 42, .5) if a.variant == "recent" else C.RECENCY):
        # every season's daily ratings at once, in parallel, cached
        rated = {} if a.variant in ("damp", "ft44") else model_daily.many(a.seasons)
    for season in a.seasons:
        start = f"{season}-01-01" if a.variant == "jan" else None
        with patch.object(C, "HCA_EFF", C.HCA_EFF * .9 if a.variant == "hca" else C.HCA_EFF):
            bets, sides = replay(season, a.line, start, a.variant, rated.get(season))
        allb += bets
        n_lined = sum(1 for r in gamelog.load(season) if r["close_spread"] is not None)
        print(f"\n{season}: {len(gamelog.load(season))} games, {n_lined} with a closing spread")
        if not sides:
            print("No eligible observations for this window.")
        report(str(season), bets)
        sides_report(str(season), [x for x in sides if "edge" in x])
        accuracy_report(str(season), sides)
    if len(a.seasons) > 1:
        print()
        report("all", allb)


if __name__ == "__main__":
    main()
