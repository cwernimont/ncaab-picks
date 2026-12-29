"""Does fading the crowd's likely side pay in national TV games? Pre-registered in lab/IDEAS.md. The same file in both desks.

    python -m lab.studies.tv_fade          # asks ESPN once for each day's TV channels, kept in lab/out/tv.json

A stand-in: nobody's bets are seen, only which games the casual bettor could watch.
"""
import json
import math
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from lab import fetched, lines
from lab.studies.clv_value import boot, pct
from quant import config as C
from quant.betting import markets
from quant.data import gamelog

EXPLORE, HOLDOUT, LAST = (2016, 2017, 2018, 2019, 2020, 2021), (2022, 2023, 2026, 2027), "2026-12-27"
SPORT, QUERY, CHANNELS = {
    "nba": ("nba", "", {"ABC", "ESPN", "TNT", "NBC", "Prime Video", "Peacock"}),
    "ncaab": ("mens-college-basketball", "&groups=50&limit=400", {"ABC", "CBS", "Fox", "FOXNET", "NBC", "ESPN", "ESPN2", "FS1", "TNT", "TBS", "truTV"}),
}[C.SPORT]


def _day(d: str):
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/{SPORT}/scoreboard?dates={d.replace('-', '')}{QUERY}"
    for k in range(4):
        try:
            events = json.load(urllib.request.urlopen(url, timeout=40))["events"]
            return d, {e["id"]: sorted({n for b in e["competitions"][0].get("broadcasts") or [] if b.get("market") == "national" for n in b["names"]}) for e in events}
        except (OSError, ValueError):
            time.sleep(2 ** k)
    return d, None


def fetch() -> dict:
    """{day: {game_id: [national channels]}} for every day with a line."""
    got = fetched.load("tv")
    days = {r["date"] for s in EXPLORE + HOLDOUT for r in gamelog.load(s) if r["close_spread"] is not None or r["close_total"] is not None}
    with ThreadPoolExecutor(6) as ex:
        new = {d: v for d, v in ex.map(_day, sorted(d for d in days - set(got) if d <= LAST)) if v}
    if new:
        fetched.save("tv", got := {**got, **new})
    return got


def regular(r: dict) -> bool:
    """NBA: the regular season. College: before March 15, so no NCAA tournament."""
    return r["season_type"] == 2 if C.SPORT == "nba" else not "03-15" <= r["date"][5:] < "09"


def bets(seasons) -> list[dict]:
    """One row a game and market: the underdog at the closing spread, the under at the closing total."""
    tv, out = fetch(), []
    for s in seasons:
        for r in map(lines.clean, gamelog.load(s)):
            if r["date"] > LAST or not regular(r):
                continue
            on = bool(CHANNELS & set(tv.get(r["date"], {}).get(str(r["game_id"]), ())))
            for market, line in (("spread", r["close_spread"]), ("total", r["close_total"])):
                if line is None or (market == "spread" and line == 0):
                    continue
                side = "under" if market == "total" else "away" if line < 0 else "home"
                res = markets.grade(market, side, -line if side == "away" else line, r["h_pts"], r["a_pts"])
                out.append({"season": s, "date": r["date"], "market": market, "tv": on, "res": res,
                            "pay": {"W": markets.payout(r[f"close_{side}_price"] or C.DEFAULT_PRICE), "L": -1.0}.get(res, 0.0)})
    return out


def show(name: str, b: list[dict]) -> tuple[float, float, int, float]:
    w, l = (sum(x["res"] == k for x in b) for k in "WL")
    if not w + l:
        return 0, 1, 0, 0
    p, ret = w / (w + l), boot(b, lambda r: r["pay"])
    pv = .5 * math.erfc((p - .5) / math.sqrt(.25 / (w + l)) / math.sqrt(2))
    print(f"  {name:<22}{p:.1%} of {w + l:<6} p={pv:.3f}  return {pct(ret)}")
    return p, pv, w + l, ret[0]


def main() -> None:
    explore, hold = bets(EXPLORE), None
    for market, side in (("spread", "underdog"), ("total", "under")):
        print(f"{side} at the close, explore {EXPLORE[0]}-{EXPLORE[-1]}")
        rows = [r for r in explore if r["market"] == market]
        p, pv, _, _ = show("on national TV", [r for r in rows if r["tv"]])
        show("not on TV (shown only)", [r for r in rows if not r["tv"]])
        for s in EXPLORE:
            show(str(s), [r for r in rows if r["tv"] and r["season"] == s])
        if not (p > .5238 and pv < .025):
            print("  FAILS explore, holdout not opened")
            continue
        hold = hold or bets(HOLDOUT)
        rows = [r for r in hold if r["market"] == market]
        print(f"{side} at the close, holdout {HOLDOUT}")
        p, _, n, ret = show("on national TV", [r for r in rows if r["tv"]])
        show("not on TV (shown only)", [r for r in rows if not r["tv"]])
        for s in HOLDOUT:
            show(str(s), [r for r in rows if r["tv"] and r["season"] == s])
        print("  PASSES" if p > .5238 and n >= 200 and ret > 0 else "  FAILS")


if __name__ == "__main__":
    main()
