"""When two teams meet again, does the opener lean on the first game? Pre-registered in lab/IDEAS.md (#90).

    python -m lab.studies.rematch_opener      # needs lab/out/market_memory (python -m lab.studies.market_memory first)
"""
import pickle
import statistics as st

import numpy as np

from lab.lines import close_ok
from lab.studies import market_memory as MM, predicted_move as PM, repeat_moves as RM
from lab.studies.clv_value import boot
from quant.data import gamelog

SEASON, NOT_A_LINE = 2026, {"numberfire", "teamrankings"}


def meetings(season: int):
    """(this game, the same teams' last game this season) for every rematch; both need a real closing spread before today's."""
    last = {}
    for r in sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"])):
        k = frozenset((r["home"], r["away"]))
        if k in last:
            yield r, last[k]
        if r["close_spread"] is not None and close_ok(r) and (r["book"] or "").lower() not in NOT_A_LINE:
            last[k] = r
        else:
            last.pop(k, None)


def home_court() -> float:
    """Points of closing spread one home court is worth: the average home margin over home-and-home pairs, 2016-2023."""
    v = [-(r["close_spread"] + p["close_spread"]) / 2 for s in range(2016, 2024) for r, p in meetings(s)
         if r["close_spread"] is not None and close_ok(r) and r["home"] == p["away"] and not r["neutral"] and not p["neutral"]]
    print(f"home court {st.mean(v):.2f} points, from {len(v)} home-and-home pairs of closes")
    return st.mean(v)


def first_meeting(hca: float) -> dict[str, tuple[float, float]]:
    """{game_id: (the last meeting's closing margin on today's floor, how far its result beat that close)}, toward today's home."""
    out = {}
    for r, p in meetings(SEASON):
        sign = 1 if p["home"] == r["home"] else -1
        floor = lambda g, s: 0.0 if g["neutral"] else hca * s  # noqa: E731
        out[r["game_id"]] = (sign * -p["close_spread"] + floor(r, 1) - floor(p, sign), sign * (p["h_pts"] - p["a_pts"] + p["close_spread"]))
    return out


def main() -> None:
    m = "spread"
    num, past, met = MM._numbers((m, MM.tuned(False)[m])), RM.history(m), first_meeting(home_court())
    bad = {r["game_id"] for r in gamelog.load(SEASON) if any(f in (r["line_flag"] or "") for f in RM.FLAGS[m][:2])}
    base, more = [], []
    for g in sorted(pickle.loads((MM.OUT / "games.pkl").read_bytes()), key=lambda g: (g["date"], g["game_id"])):
        i, o = g["game_id"], g["open"]["home_spread"]
        if g["season"] != SEASON or i in bad or i not in num or i not in past or not g["gaps"].get(m) or o is None:
            continue
        x = (num[i] + o, past[i])
        base.append({**g, "extra": {m: x}})
        more.append({**g, "extra": {m: (*x, *((met[i][0] + o, met[i][1]) if i in met else (0.0, 0.0)))}})
    A, B = ({p["game_id"]: p for p in PM.predict(G, m)[0] if p["game_id"] in met} for G in (base, more))
    print(f"{len(base)} games of {SEASON}, {len(A)} of them rematches we predict")
    ca, cb = (float(MM.corr(list(P.values()))) for P in (A, B))
    print(f"correlation with the real move on rematches: {ca:+.3f} -> {cb:+.3f}")
    for name, P in (("repeat-moves model", A), ("with the first meeting", B)):
        PM.line(name, [p for p in P.values() if p["pred"] > 0])
    add = [{"date": q["date"], "v": (q["exp"] if q["pred"] > 0 else 0) - (A[i]["exp"] if A[i]["pred"] > 0 else 0)} for i, q in B.items()]
    t = [x * len(add) for x in boot(add, lambda r: r["v"])]
    b = PM.predict(more, m)[1]
    k = len(more[0]["gaps"][m]) + 4
    print(f"adds {t[0]:+.1f} expected units [{t[1]:+.1f}, {t[2]:+.1f}]; from January a point of old line moves it {b[k - 2] + b[2 * k - 2]:+.3f}, of surprise {b[k - 1] + b[2 * k - 1]:+.3f}")
    print("GOES ON to 2027, after 2027-03-15" if t[1] > 0 and cb > ca else "FAILS, 2027 never read")


if __name__ == "__main__":
    main()
