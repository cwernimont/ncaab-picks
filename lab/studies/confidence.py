"""Which bets deserve more confidence, and which rules should stop betting? Pre-registered in lab/IDEAS.md. The same file in both desks.

    python -m lab.studies.confidence [--publish]      # needs lab/out/market_memory/settings.pkl at the NCAAB desk (python -m lab.studies.market_memory)
"""
import json
import pickle
import sys

from lab import lines
from lab.studies import market_memory as MM, predicted_move as PM, repeat_moves as RM
from lab.studies.clv_value import boot, pct, value
from quant import config as C
from quant.betting import shadow
from quant.data import gamelog

CUT = .02
COLLEGE = C.SPORT == "ncaab"
LUCK = ["edge-luck-spread-open", "edge-luck-total-open"]
CACHE = MM.OUT / "confidence.pkl"


def games() -> tuple[list[dict], dict[str, list[dict]]]:
    if not CACHE.exists() or any(CACHE.stat().st_mtime < gamelog.path(s).stat().st_mtime for s in (2026, 2027)):
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_bytes(pickle.dumps(PM.games()))
    return pickle.loads(CACHE.read_bytes())


def predicted(gs: list[dict], market: str) -> list[dict]:
    """College only. Every opener's better side and predicted return, walk-forward, from the inputs the live rule reads."""
    num, past = MM._numbers((market, MM.tuned(False)[market])), RM.history(market)
    flagged = {r["game_id"] for s in (2026, 2027) for r in gamelog.load(s) if not lines.OPEN[market](r)}
    use = []
    for g in gs:
        i, o = g["game_id"], g["open"][PM.KEY[market]]
        if i in num and i in past and i not in flagged and g["gaps"].get(market) and o is not None:
            use.append({**g, "extra": {market: (num[i] + (o if market == "spread" else -o), past[i])}})
    return PM.predict(use, market)[0]


def dropped() -> None:
    """The rule written in lab/IDEAS.md, read off the published replay."""
    doc = json.loads(C.SHADOW_REPLAY.read_text())["rules"]
    print("== Which rules stop betting ==")
    for r in shadow.RULES:
        q = doc.get(r.id) or {}
        n, since, why = q.get("n") or 0, q.get("holdout") or {}, ""
        if r.entry in ("open", "first"):
            if n >= 100 and (q.get("worth_hi") or 0) < 0:
                why = "its line moves don't cover the cut"
        elif shadow.history(q) == "failed" or (n >= 100 and ((q["roi"] or 0) <= 0 or ((since.get("n") or 0) >= 100 and since["roi"] <= 0))):
            why = "no profit in past seasons"
        w = "" if q.get("worth_lo") is None else f"  expected {q['worth']:+.1%} [{q['worth_lo']:+.1%}, {q['worth_hi']:+.1%}]"
        print(f"  {'DROP' if why else 'keep':<5}{r.id:<34}{r.entry:<8}{n:>6} bets, profit {(q.get('roi') or 0):+.1%}, since found {(since.get('roi') or 0):+.1%} ({since.get('n') or 0}){w}  {why}")


def main() -> None:
    dropped()
    if not COLLEGE:
        return  # NBA: only new games may judge the predicted totals (lab/IDEAS.md, #48)
    gs, today = games()
    gs = sorted(gs, key=lambda g: (g["date"], g["game_id"]))
    by, H = {g["game_id"]: g for g in gs}, []
    print(f"\n== Higher confidence: predicted return above {CUT:.0%} ==\n  {'':<34}{'n':>6} (2026/27)  {'expected ROI':<26}{'2026':<26}{'2027':<26}{'real ROI':<26}expected a week")
    for m in PM.SIDES:
        P = predicted(gs, m)
        hi, mid = [p for p in P if p["pred"] > CUT], [p for p in P if 0 < p["pred"] <= CUT]
        PM.line(f"{m}: above {CUT:.0%}", hi)
        PM.line(f"{m}: 0 to {CUT:.0%}", mid)
        PM.line(f"{m}: below 0", [p for p in P if p["pred"] <= 0])
        s = [[p for p in hi if p["season"] == y] for y in (2026, 2027)]
        pays = all(len(v) > 9 and boot(v, lambda r: r["exp"])[1] > 0 for v in s)
        gap = boot_gap(hi, mid)
        real = boot(hi, lambda r: r["real"])[0]
        print(f"    pays in both seasons {pays}; better than 0 to {CUT:.0%} by {pct(gap)}; real above zero {real > 0}: {'PASSES' if pays and gap[1] > 0 and real > 0 else 'FAILS'}")
        H += [{**p, "market": m} for p in hi]
        luck = [{**value(by[b["game_id"]], m, b["side"], b["line"], b["price"]), "side": b["side"], "game_id": b["game_id"]}
                for r in LUCK for b in today.get(r, []) if b["market"] == m and b["game_id"] in by and b["clv"] is not None]
        if luck:
            side = {p["game_id"]: p["side"] for p in hi}
            PM.line(f"{m}: luck rule", luck)
            PM.line(f"{m}: luck rule, not above {CUT:.0%}", [b for b in luck if side.get(b["game_id"]) != b["side"]])
            PM.line(f"{m}: the two together", PM.union(hi + luck))
    if "--publish" in sys.argv:
        r = lambda x: None if x is None else round(x, 4)  # noqa: E731
        doc = {"made": max(b["date"] for b in H), "seasons": [2026, 2027]}
        for k, v in {"all": H, **{m: [b for b in H if b["market"] == m] for m in PM.SIDES}}.items():
            e = boot(v, lambda b: b["exp"])
            won, lost = (sum(1 for b in v if b["real"] > 0), sum(1 for b in v if b["real"] < 0))
            doc[k] = {"n": len(v), "w": won, "l": lost, "roi": r(boot(v, lambda b: b["real"])[0]), "worth": r(e[0]), "worth_lo": r(e[1]), "worth_hi": r(e[2])}
        C.CONFIDENT_PAST.write_text(json.dumps(doc, indent=1) + "\n")


def boot_gap(a: list[dict], b: list[dict]) -> tuple[float, float, float]:
    """Mean expected return of `a` minus `b`, its 95% range, whole days resampled."""
    import random
    from collections import defaultdict
    d = defaultdict(lambda: [0.0, 0, 0.0, 0])
    for k, rows in ((0, a), (2, b)):
        for r in rows:
            d[r["date"]][k] += r["exp"]
            d[r["date"]][k + 1] += 1
    days, rng = list(d.values()), random.Random(1222)

    def gap(v):
        x, n, y, m = map(sum, zip(*v))
        return x / n - y / m
    out = sorted(gap(rng.choices(days, k=len(days))) for _ in range(1000))
    return gap(days), out[25], out[975]


if __name__ == "__main__":
    main()
