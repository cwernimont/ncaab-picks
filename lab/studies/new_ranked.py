"""Are teams that just entered the AP poll priced too high? Pre-registered in lab/IDEAS.md (#91).

    python -m lab.studies.new_ranked      # the first run reads ~1,700 past scoreboards from ESPN (a few minutes)
"""
import json
import math
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from lab.lines import close_ok
from lab.studies.clv_value import boot, pct
from quant import config as C
from quant.betting import markets, shadow
from quant.data import gamelog, net

RANKS = Path(__file__).resolve().parents[1] / "out" / "ranks.json"
URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={}&groups=50&limit=400"
EXPLORE, HOLDOUT = range(2016, 2022), (2022, 2023, 2026, 2027)
NOT_A_LINE = {"numberfire", "teamrankings"}  # sites' own projections saved as closes (#88)


def ranks() -> dict[str, dict]:
    """{day: {game_id: {"home": rank, "away": rank}}} as ESPN's scoreboard showed them; 99 = unranked."""
    got = json.loads(RANKS.read_text()) if RANKS.exists() else {}
    todo = sorted({r["date"] for s in (*EXPLORE, *HOLDOUT) for r in gamelog.load(s)} - set(got))

    def one(day):
        try:
            ev = json.loads(net.get(URL.format(day.replace("-", ""))))["events"]
            return day, {e["id"]: {c["homeAway"]: (c.get("curatedRank") or {}).get("current") for c in e["competitions"][0]["competitors"]} for e in ev}
        except Exception as e:
            print(f"  {day}: {type(e).__name__}")
            return day, None
    if todo:
        with ThreadPoolExecutor(6) as pool:
            got.update({d: v for d, v in pool.map(one, todo) if v is not None})
        RANKS.parent.mkdir(parents=True, exist_ok=True)
        RANKS.write_text(json.dumps(got))
    return got


def events(seasons, seen) -> list[dict]:
    """Every game with a team that joined or left the poll since its last game: the side to bet, and why."""
    out = []
    for s in seasons:
        was = {}
        for r in sorted(gamelog.load(s), key=lambda r: (r["date"], r["game_id"])):
            now = (seen.get(r["date"]) or {}).get(r["game_id"])
            if not now or r["date"][5:] >= "03-08" and r["date"][5:] < "07":
                continue
            side = {}
            for me, other in (("home", "away"), ("away", "home")):
                ranked = (now.get(me) or 99) <= 25
                if r[me] in was and was[r[me]] != ranked:
                    side["joined" if ranked else "left"] = other if ranked else me
                was[r[me]] = ranked
            if side:
                out.append({"season": s, "row": r, "why": "+".join(sorted(side)), "sides": set(side.values())})
    return out


def bets(ev) -> list[dict]:
    out = []
    for e in ev:
        r = e["row"]
        if len(e["sides"]) != 1 or r["close_spread"] is None or not close_ok(r) or (r["book"] or "").lower() in NOT_A_LINE:
            continue
        side = next(iter(e["sides"]))
        res = markets.grade("spread", side, r["close_spread"] if side == "home" else -r["close_spread"], r["h_pts"], r["a_pts"])
        pay = {"W": markets.payout(r[f"close_{side}_price"] or C.DEFAULT_PRICE), "L": -1.0}.get(res, 0.0)
        out.append({"season": e["season"], "date": r["date"], "res": res, "pay": pay, "why": e["why"]})
    return out


def record(b) -> tuple[float, float, int]:
    w, l = (sum(x["res"] == k for x in b) for k in "WL")
    p = w / (w + l)
    return p, .5 * math.erfc((p - .5) / math.sqrt(.25 / (w + l)) / math.sqrt(2)), w + l


def show(name, b) -> tuple[float, float, int]:
    p, pv, n = record(b)
    print(f"{name}: {p:.1%} of {n}, p={pv:.3f}, ROI {pct(boot(b, lambda r: r['pay']))}")
    for why in ("joined", "left"):
        q = record([x for x in b if x["why"] == why])
        print(f"   {why:<7} {q[0]:.1%} of {q[2]}")
    print("   by season " + "  ".join(f"{s} {record([x for x in b if x['season'] == s])[0]:.1%} ({record([x for x in b if x['season'] == s])[2]})" for s in sorted({x["season"] for x in b})))
    return p, pv, n


def main() -> None:
    seen = ranks()
    ev = events(EXPLORE, seen)
    days = Counter(date.fromisoformat(e["row"]["date"]).strftime("%a") for e in ev)
    every = Counter(date.fromisoformat(r["date"]).strftime("%a") for s in EXPLORE for r in gamelog.load(s)
                    if min((v or 99) for v in ((seen.get(r["date"]) or {}).get(r["game_id"]) or {"x": 99}).values()) <= 25)
    print("CHECK, share of games with a ranked team where a team had just joined or left: "
          + "  ".join(f"{d} {days[d] / max(every[d], 1):.0%} ({days[d]})" for d in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")))
    if sum(days[d] for d in ("Mon", "Tue", "Wed", "Thu")) < sum(days.values()) / 2:
        return print("STOP: the ranks don't look like that day's")
    p, pv, _ = show("explore", bets(ev))
    if not (p > .5238 and pv < .05):
        return print("FAILS explore, holdout not opened")
    p, _, n = show("holdout", bets(events(HOLDOUT, seen)))
    print("PASSES" if p > .5238 and n >= 200 else "FAILS")


if __name__ == "__main__":
    main()
