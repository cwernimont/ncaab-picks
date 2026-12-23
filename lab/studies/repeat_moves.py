"""Does DraftKings keep opening the same teams wrong? Pre-registered in lab/IDEAS.md. The same file in both desks.

    python -m lab.studies.repeat_moves      # needs lab/out/market_memory (python -m lab.studies.market_memory first)
"""
import pickle
from collections import defaultdict
from datetime import date, timedelta

import numpy as np

from lab.studies import market_memory as MM, predicted_move as PM
from lab.studies.clv_value import SIDES, boot, pct
from quant import config as C
from quant.data import gamelog

LAST, LEAST = 5, 3
BASE_MARKET = C.SPORT == "ncaab"  # the baseline holds the market number only where that study passed
FLAGS = {"spread": ("open_side", "open_flip", "close_"), "total": ("open_total",)}


def history(market: str) -> dict[str, float]:
    """{game_id: the two teams' recent average move, toward home / over}, known the evening the opener posts."""
    out = {}
    for s in (2026, 2027):
        rows = sorted(gamelog.load(s), key=lambda r: (r["date"], r["game_id"]))
        past, i = defaultdict(list), 0
        for r in rows:
            eve = (date.fromisoformat(r["date"]) - timedelta(days=1)).isoformat()
            while rows[i]["date"] < eve:
                p, i = rows[i], i + 1
                o, c = p[f"open_{market}"], p[f"close_{market}"]
                if o is None or c is None or any(f in (p["line_flag"] or "") for f in FLAGS[market]):
                    continue
                mv = o - c if market == "spread" else c - o
                past[p["home"]].append(mv)
                past[p["away"]].append(-mv if market == "spread" else mv)
            h, a = past[r["home"]][-LAST:], past[r["away"]][-LAST:]
            if min(len(h), len(a)) >= LEAST:
                out[r["game_id"]] = sum(h) / len(h) + (-1 if market == "spread" else 1) * sum(a) / len(a)
    return out


def main() -> None:
    games = sorted(pickle.loads((MM.OUT / "games.pkl").read_bytes()), key=lambda g: (g["date"], g["game_id"]))
    best = MM.tuned(False)
    for m in SIDES:
        num, past = MM._numbers((m, best[m])), history(m)
        flagged = {r["game_id"] for s in (2026, 2027) for r in gamelog.load(s) if any(f in (r["line_flag"] or "") for f in FLAGS[m][:2])}
        G = []
        for g in games:
            i, o = g["game_id"], g["open"][PM.KEY[m]]
            if i in num and i in past and i not in flagged and g["gaps"].get(m) and o is not None:
                base = (num[i] + (o if m == "spread" else -o),) if BASE_MARKET else ()
                G.append(({**g, "extra": {m: base}}, {**g, "extra": {m: (*base, past[i])}}))
        got = [{p["game_id"]: p for p in PM.predict([x[k] for x in G], m)[0]} for k in (0, 1)]
        fair, b = m in C.WORTH_FAIR, PM.predict([x[1] for x in G], m)[1]
        print(f"\n{m.upper()}S, {len(G)} games, close {'passed' if fair else 'FAILED the fairness test'}")
        mv = [(x[1]["extra"][m][-1], PM.moved(x[0], m)) for x in G if PM.moved(x[0], m) is not None]
        print(f"  recent moves against this move, alone: correlation {np.corrcoef(*zip(*mv))[0, 1]:+.3f}")
        print(f"  {'':<34}{'n':>6} (2026/27)  {'expected ROI':<26}{'2026':<26}{'2027':<26}{'real ROI':<26}expected a week")
        cor = []
        for name, P in zip(("baseline", "with recent moves"), got):
            PM.line(name, [p for p in P.values() if p["pred"] > 0])
            cor.append([float(MM.corr([p for p in P.values() if p["season"] == s])) for s in (2026, 2027)])
        add = [{"date": q["date"], "v": (q["exp"] if q["pred"] > 0 else 0) - (got[0][i]["exp"] if got[0][i]["pred"] > 0 else 0)} for i, q in got[1].items()]
        t = [x * len(add) for x in boot(add, lambda r: r["v"])]
        bets = [p for p in got[1].values() if p["pred"] > 0]
        by = {s: [p for p in bets if p["season"] == s] for s in (2026, 2027)}
        pays = all(len(v) > 9 and boot(v, lambda r: r["exp"])[1] > 0 and (fair or boot(v, lambda r: r["real"])[0] > 0) for v in by.values())
        better = all(x > y for x, y in zip(cor[1], cor[0]))
        k = len(G[0][1]["gaps"][m]) + len(G[0][1]["extra"][m])
        print(f"  correlation 2026/27: {cor[0]} -> {cor[1]}; a point of recent move adds {b[k - 1]:+.3f}, {b[2 * k - 1]:+.3f} more from January")
        print("  real by season: " + ", ".join(f"{s} {pct(boot(v, lambda r: r['real'])) if len(v) > 9 else 'too few'}" for s, v in by.items()))
        print(f"  adds {t[0]:+.1f} expected units [{t[1]:+.1f}, {t[2]:+.1f}].  pays {pays}, predicts better {better}, adds {t[1] > 0}: {'PASSES' if pays and better and t[1] > 0 else 'FAILS'}")


if __name__ == "__main__":
    main()
