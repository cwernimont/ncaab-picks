"""Does a rule's bet win more often when the model sits on the same side? (pre-registered in lab/IDEAS.md)

Only rules that ignore the model can answer. Explore bets every one of them at the consensus close
of 2017-2023; confirm bets them as the shadow replay does in 2026-2027 (openers with evening
information). The edge projection is walk-forward and calibrated, as the Today tab prints it.

    python -m lab.studies.agreement            # explore and confirm
    python -m lab.studies.agreement forward    # the paper book so far

Write-up: lab/findings/2026-12-22-agreement.md.
"""
import math
import random
import sys
from collections import defaultdict
from dataclasses import replace

from lab.studies import honest_opener as HO, shadow_replay as SR
from quant.betting import markets, shadow

EXPLORE = {"spread": range(2017, 2024), "total": range(2018, 2024)}
# rubric-* is chosen for disagreeing with our own ratings, so it isn't free of the model
RULES = [r for r in shadow.RULES if r.id not in SR.MODEL_RULES and not r.id.startswith(("rubric", "edge"))]
MATCH = 0.05  # the page calls anything closer than this a match


def edge(market: str, side: str, line: float, m, t) -> float | None:
    """Points the model sits toward `side`, from the number bet (web/js/advice.js, modelEdge)."""
    if (m if market == "spread" else t) is None:
        return None
    return {"home": lambda: line + m, "away": lambda: line - m, "over": lambda: t - line, "under": lambda: line - t}[side]()


def explore_bets() -> list[dict]:
    seasons = list(EXPLORE["spread"])
    by = {g["game_id"]: g for g in SR.rows(seasons)}
    bets = SR.replay(seasons, [replace(r, entry="close") for r in RULES])
    return [{**b, "edge": edge(b["market"], b["side"], b["line"], by[b["game_id"]]["em_close"], by[b["game_id"]]["et_close"])}
            for b in bets if b["season"] in EXPLORE[b["market"]]]


def confirm_bets() -> list[dict]:
    opens = [r for r in RULES if r.entry == "open"]
    out = []
    for g, v in HO.views("evening"):
        for b in (HO.grade(g, v, r) for r in opens):
            if b:
                out.append({**b, "edge": edge(b["market"], b["side"], b["line"], v["m"], v["t"])})
    by = {g["game_id"]: g for g in SR.rows()}
    for b in SR.replay(rules=[r for r in RULES if r.entry != "open"]):
        g = by[b["game_id"]]
        out.append({**b, "edge": edge(b["market"], b["side"], b["line"], g["em_close"], g["et_close"])})
    return out


def model_alone(explore: bool) -> str:
    """After the fact: every game bet on the model's side at the same lines, no rule involved."""
    out = []
    games = ([(g, SR._line(g, "close"), g["em_close"], g["et_close"]) for g in SR.rows(list(EXPLORE["spread"]))] if explore
             else [(g, v["line"], v["m"], v["t"]) for g, v in HO.views("evening") if not v["minor_post"]])
    for market, sides in (("spread", ("home", "away")), ("total", ("over", "under"))):
        bs = []
        for g, line, m, t in games:
            for side in sides:
                n = shadow.side_line(line, market, side)
                e = None if n is None else edge(market, side, n, m, t)
                if e is not None and e > MATCH and (not explore or g["season"] in EXPLORE[market]):
                    price = shadow.side_price(line, side) or -110
                    res = markets.grade(market, side, n, g["h_pts"], g["a_pts"])
                    bs.append({"result": res, "price": price, "profit": markets.payout(price) if res == "W" else -1.0 if res == "L" else 0.0})
        out.append(f"{market}s {cell(bs)}")
    return "   ".join(out)


def once(bets: list[dict]) -> list[dict]:
    """One bet per game, market and side (the first rule's), however many rules made it."""
    return list({(b["game_id"], b["market"], b["side"]): b for b in reversed(bets)}.values())


def cell(bs: list[dict]) -> str:
    s = [b for b in bs if b["result"] in "WL"]
    if not s:
        return f"{'-':<34}"
    w = sum(b["result"] == "W" for b in s)
    be = sum(1 / (1 + markets.payout(b["price"])) for b in s) / len(s)
    return f"{f'{w}-{len(s) - w}':>10} {w / len(s):6.1%} ROI {sum(b['profit'] for b in s) / len(s):+6.1%} (BE {be:.1%})"


def split(bs: list[dict]) -> tuple[list[dict], list[dict]]:
    return [b for b in bs if b["edge"] is not None and b["edge"] > MATCH], [b for b in bs if b["edge"] is not None and b["edge"] < -MATCH]


def gap(yes: list[dict], no: list[dict]) -> tuple[float, float, float]:
    """(win-rate difference, its 95% half-width, one-sided p)."""
    n = [[b["result"] == "W" for b in x if b["result"] in "WL"] for x in (yes, no)]
    if not all(n):
        return 0.0, 0.0, 1.0
    p = [sum(x) / len(x) for x in n]
    q = sum(map(sum, n)) / sum(map(len, n))
    d, se0 = p[0] - p[1], math.sqrt(q * (1 - q) * sum(1 / len(x) for x in n)) or 1.0
    return d, 1.96 * math.sqrt(sum(a * (1 - a) / len(x) for a, x in zip(p, n))), 0.5 * math.erfc(d / se0 / math.sqrt(2))


def by_day(bs: list[dict], sims: int = 2000) -> str:
    """After the fact: the gap's 95% range when whole days are resampled, so opposite sides of one game
    and shared slates can't make it look surer than it is."""
    days = defaultdict(lambda: [0, 0, 0, 0])
    for i, part in enumerate(split(bs)):
        for b in part:
            if b["result"] in "WL":
                days[b["date"]][2 * i] += b["result"] == "W"
                days[b["date"]][2 * i + 1] += 1
    rows, rng, out = list(days.values()), random.Random(1222), []
    for _ in range(sims):
        w, n, x, m = map(sum, zip(*rng.choices(rows, k=len(rows))))
        out.append(w / n - x / m)
    out.sort()
    return f"[{out[int(.025 * sims)]:+.1%}, {out[int(.975 * sims)]:+.1%}], above zero {sum(v > 0 for v in out) / sims:.1%}"


def show(name: str, bs: list[dict]) -> None:
    yes, no = split(bs)
    d, h, p = gap(yes, no)
    print(f"  {name:<34} agrees {cell(yes)}   disagrees {cell(no)}   gap {d:+.1%} ±{h:.1%} p {p:.3f}")


def forward_bets() -> list[dict]:
    """The paper book's own bets, by the model's view recorded when each was posted (on time, from 2026-12-23). Rules retired on
    2026-12-29 stopped posting that day, so from then on their bets come from the replay (lab/IDEAS.md, written before any read)."""
    free = {r.id for r in RULES}
    bets = [{"rule": p.rule, "market": p.market, "side": p.side, "game_id": p.game_id, "date": p.date, "result": p.result,
             "price": p.price, "profit": p.profit, "edge": p.model_edge}
            for p in shadow.load() if p.rule in free and p.model_edge is not None and not p.late and p.result in ("W", "L", "P")]
    have, gone = {(b["game_id"], b["rule"]) for b in bets}, {r.id for r in RULES if r.status == "retired"}
    return bets + [b for b in confirm_bets() if b["rule"] in gone and b["date"] >= "2026-12-29" and (b["game_id"], b["rule"]) not in have]


def forward() -> None:
    bets = forward_bets()
    print(f"FORWARD: {len(bets)} graded bets with the model's view recorded")
    for m in ("spread", "total"):
        show(f"all model-free {m}s", once([b for b in bets if b["market"] == m]))


def main() -> None:
    if "forward" in sys.argv[1:]:
        return forward()
    for name, bets in (("EXPLORE: the consensus close", explore_bets()), ("CONFIRM: 2026-2027, as the paper book bets", confirm_bets())):
        print(f"\n{name}: {len(bets)} rule bets, {sum(b['edge'] is None for b in bets)} without a projection (first two weeks)")
        tests = [("1 dk-dog-10-open", [b for b in bets if b["rule"] == "dk-dog-10-open"]),
                 ("2 all model-free spreads", once([b for b in bets if b["market"] == "spread"])),
                 ("3 all model-free totals", once([b for b in bets if b["market"] == "total"]))]
        for t in tests:
            show(*t)
        print("  gap by whole days: " + "   ".join(f"{label}: {by_day(bs)}" for label, bs in tests))
        print("  the model's side of every game, no rule: " + model_alone("EXPLORE" in name))
        print("  by how far the model agrees (or disagrees)")
        for label, bs in tests:
            print(f"  {label}: " + "  ".join(f"{c:+d}+ {cell([b for b in bs if b['edge'] is not None and b['edge'] * (1 if c > 0 else -1) >= abs(c)])}" for c in (-3, -1, 1, 2, 3)))
        by = defaultdict(list)
        for b in bets:
            by[b["rule"]].append(b)
        print("  each rule alone")
        for r in RULES:
            show(r.id, by[r.id])


if __name__ == "__main__":
    main()
