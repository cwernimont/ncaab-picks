"""Does scaling to the openers up so far change which openers we bet? Registered in lab/IDEAS.md.

    python -m lab.studies.part_slate
"""
import random
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date

from lab.studies import honest_opener as HO, shadow_replay as SR
from lab.studies.clv_value import boot, pct
from quant import config as C
from quant.betting import shadow
from quant.model.core import calibrate

LUCK = ("edge-luck-spread-open", "edge-luck-total-open")
RULES = [r for r in shadow.RULES if r.id in LUCK + ("edge-spread-open", "edge-total-open", "model-under-open-3", "shade-agree-total-open")]
DRAWS, LAST, WAYS = 5, "2026-12-27", ("whole", "last", "first", "up")
KEYS = (("m", "edge", "spread"), ("t", "edge", "total"), ("m_eff", "base", "spread"), ("t_eff", "base", "total"))
ENOUGH = C.CALIBRATE_MIN_GAMES


def fits(slate: list[dict]) -> list[dict]:
    """The four scales after each game of `slate` in order, None where fewer than ENOUGH lines were up."""
    s, out = {k: [0.0, 0.0, 0] for k, *_ in KEYS}, []
    for g in slate:
        for k, _, market in KEYS:
            x = g[market]
            if x is not None:
                s[k][0] += g[k] * x
                s[k][1] += g[k] ** 2
                s[k][2] += 1
        out.append({k: None if s[k][2] < ENOUGH else round(min(max(s[k][0] / s[k][1], C.CALIBRATE_BOUNDS[mk][0]), C.CALIBRATE_BOUNDS[mk][1]), 4)
                    for k, _, mk in KEYS})
    return out


def bet(rule, g: dict, v: dict, scale: dict):
    return HO.grade(g, {**v, **{k: v[k] * scale[k] for k in scale}}, rule)


def day_bets(job) -> list[dict]:
    """Every bet any way makes on one day: {rule, date, exp, draw, ways: set}."""
    day, slate, games, last = job
    out, final = [], fits(slate)[-1]
    whole = {k: final[k] or 1.0 for k in final}  # the replay's own rule below ENOUGH lines: no scale
    for draw in range(DRAWS):
        order = random.Random(f"{day}-{draw}").sample(slate, len(slate))
        steps = [{k: x[k] or last[k] for k in x} for x in fits(order)]
        at = {g["id"]: i for i, g in enumerate(order)}
        for g, v in games:
            seen = steps[at[g["game_id"]]:]
            tries = list({tuple(x.values()): x for x in seen}.values())
            for r in RULES:
                hits = {}
                for way, x in (("whole", whole), ("last", last), ("first", seen[0])):
                    b = bet(r, g, v, x)
                    if b:
                        hits[way] = b
                up = hits.get("first") or next((b for x in tries for b in (bet(r, g, v, x),) if b), None)
                if up:
                    hits["up"] = up
                for side in {b["side"] for b in hits.values()}:
                    b = next(b for b in hits.values() if b["side"] == side)
                    out.append({"rule": r.id, "date": day, "exp": b["worth"], "draw": draw, "ways": {w for w, x in hits.items() if x["side"] == side}})
    return out


def jobs() -> list[tuple]:
    from lab.studies.strategy_replay import load
    proj, slates = HO.projections()["evening"], defaultdict(list)
    for g in load(SR.SEASONS, clean=False):
        p = proj.get(g["game_id"])
        if p and g["date"] <= LAST and (g["open_spread"] is not None or g["open_total"] is not None):
            slates[g["date"]].append({"id": g["game_id"], "m": p["edge"][0], "t": p["edge"][1], "m_eff": p["base"][0], "t_eff": p["base"][1],
                                      "spread": None if g["open_spread"] is None else -g["open_spread"], "total": g["open_total"]})
    games = defaultdict(list)
    for g, v in HO.views("evening-raw"):
        if v["m"] is not None and any(x["id"] == g["game_id"] for x in slates.get(g["date"], ())):
            games[g["date"]].append((g, v))
    out, last, when = [], None, None
    for d in sorted(slates):
        end = fits(slates[d])[-1]
        same = calibrate([(g["m"], g["spread"]) for g in slates[d] if g["spread"] is not None], [(g["t"], g["total"]) for g in slates[d] if g["total"] is not None])
        assert (end["m"] or 1.0, end["t"] or 1.0) == (same["spread_scale"], same["total_scale"]), d
        fresh = last if last and (date.fromisoformat(d) - date.fromisoformat(when)).days < 30 else dict.fromkeys(("m", "t", "m_eff", "t_eff"), 1.0)
        if games.get(d):
            out.append((d, slates[d], games[d], fresh))
        if all(end.values()):
            last, when = end, d
    return out


def report(name: str, rows: list[dict]) -> dict:
    n = {w: sum(w in r["ways"] for r in rows) / DRAWS for w in WAYS}
    exp = lambda b: f"{pct(boot(b, lambda r: r['exp'])) if len({r['date'] for r in b}) > 1 else 'too few':<26}"  # noqa: E731
    print(f"\n{name}: " + "  ".join(f"{w} {n[w]:.0f}" for w in WAYS) + " bets")
    for w in WAYS:
        print(f"  {w:<6} all      {exp([r for r in rows if w in r['ways']])}")
    share = {}
    for w in WAYS[1:]:
        mine, base = [r for r in rows if w in r["ways"]], [r for r in rows if "whole" in r["ways"]]
        extra, missed = [r for r in mine if "whole" not in r["ways"]], [r for r in base if w not in r["ways"]]
        share[w] = len(extra) / max(len(mine), 1)
        print(f"  {w:<6} extra {share[w]:>5.1%} {exp(extra)}  missed {len(missed) / max(len(base), 1):>5.1%} {exp(missed)}  shared {exp([r for r in mine if 'whole' in r['ways']])}")
    late = [r for r in rows if "up" in r["ways"] and "first" not in r["ways"]]
    print(f"  after first sight: {len(late) / max(sum('up' in r['ways'] for r in rows), 1):.1%} of `up`'s bets")
    return share


def main() -> None:
    with ProcessPoolExecutor(4) as pool:
        rows = [r for part in pool.map(day_bets, jobs(), chunksize=4) for r in part if r["exp"] is not None]
    for r in RULES:
        report(r.id, [x for x in rows if x["rule"] == r.id])
    card = [r for r in rows if r["rule"] in LUCK]
    share = report("THE CARD'S TWO LUCK RULES", card)
    mean = lambda b: boot(b, lambda r: r["exp"])  # noqa: E731
    extra = mean([r for r in card if "up" in r["ways"] and "whole" not in r["ways"]])
    gap = mean([r for r in card if "last" in r["ways"]])[0] - mean([r for r in card if "whole" in r["ways"]])[0]
    act = share["up"] >= .10 and extra[2] < 0 and gap >= -.01
    print(f"\nextra {share['up']:.1%} of bets at {pct(extra)}; last minus whole {gap:+.1%} a bet: " + ("ACT, hand off to Model" if act else "LEAVE IT"))


if __name__ == "__main__":
    main()
