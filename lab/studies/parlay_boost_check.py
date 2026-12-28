"""Do boosted parlays pay on real results? A second check of 2026-12-23-parlay-mechanics.md, made after its first run. Same file on both desks.

    python -m lab.studies.parlay_boost_check offers      # each offer's return on real closing prices and results
    python -m lab.studies.parlay_boost_check ranges      # which leg range, chosen on 2018-21 and read on later seasons
    python -m lab.studies.parlay_boost_check favorites   # DraftKings favorites of -150 to -110: luck, bad data or real?
    python -m lab.studies.parlay_boost_check proof       # the same worth from prices alone, no fair chance assumed
    python -m lab.studies.parlay_boost_check dollars     # expected profit and the chance of being behind

Written from the raw files on purpose: it shares no code with parlay_kit or parlay_mechanics, so a mistake there would show here.
A ticket's boosted return is (1 + b) x product(odds x won) - b x product(won) - 1: the boost pays on profit only, never on the stake.
Every ticket a day allows is counted, each from different games. Two ways to average days: `one a day` counts every day the same, which is how a
once-a-day offer is used; `by games` counts a day by its tickets that share no leg. Ranges are 95%, whole days resampled.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from lab import fetched

ROOT = Path(__file__).resolve().parents[2]
SPORT = "nba" if "nba" in ROOT.name else "ncaab"
SEASONS = (2018, 2019, 2020, 2021, 2022, 2023, 2026, 2027)
SETS = (("2018-21, consensus", SEASONS[:4]), ("2022-23, consensus", (2022, 2023)), ("2026-27, DraftKings", (2026, 2027)), ("all", SEASONS))


def dec(a: float) -> float:
    return 1 + (a / 100 if a > 0 else 100 / -a)


def fair(a: float, b: float, even: bool = False) -> float:
    """Chance of the side priced `a`: the cut split evenly, or by the power method."""
    x, y = 1 / dec(a), 1 / dec(b)
    if even:
        return x / (x + y)
    lo, hi = .5, 3.
    for _ in range(50):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if x ** k + y ** k > 1 else (lo, k)
    return x ** lo


def load(when: str = "close") -> list[dict]:
    """One dict a side of a game, at the closing (or opening, DraftKings only) moneyline."""
    ml = fetched.load("parlay_lines")
    out = []
    for s in SEASONS:
        for r in csv.DictReader(open(ROOT / f"data/games/{s}.csv")):
            v = ml.get(r["game_id"], {}).get("DraftKings" if s >= 2026 else "consensus")
            if not v or not r["close_spread"]:
                continue
            h, a = v[:2] if when == "open" else v[2:]
            if not h or not a or not 1 <= 1 / dec(h) + 1 / dec(a) <= 1.15:
                continue
            m = float(r["h_pts"]) - float(r["a_pts"])
            sp = float(r["close_spread"]) if r["close_spread"] else None
            for p, o, sign in ((h, a, 1), (a, h, -1)):
                out.append({"day": r["date"], "season": s, "game": r["game_id"], "price": p, "other": o, "d": dec(p), "won": float(m * sign > 0),
                            "margin": m * sign, "spread": None if sp is None else sp * sign, "home": sign == 1, "row": r, "all": v})
    return out


def by_day(legs: list[dict]) -> list[list[dict]]:
    d = defaultdict(list)
    for r in legs:
        d[r["day"]].append(r)
    return [d[k] for k in sorted(d)]


def cells(legs: list[dict], n: int, total: float = 0) -> np.ndarray:
    """One row a day: tickets sharing no leg, mean of product(odds x won), mean of product(won), over n-leg tickets paying `total`+ in decimal odds."""
    out = []
    for day in by_day(legs):
        g = {k: i for i, k in enumerate({r["game"]: 0 for r in day})}
        if len(g) < n:
            continue
        G, d, w = (np.array(x, float) for x in zip(*((g[r["game"]], r["d"], r["won"]) for r in day)))
        ok, D, W = np.ones(len(d), bool), d, w
        last = G
        for _ in range(n - 1):  # add one leg at a time, always from a later game
            ok = ok[..., None] & (last[..., None] < G)
            D, W, last = D[..., None] * d, W[..., None] * w, np.broadcast_to(G, ok.shape)
        ok = ok & (D >= total - 1e-9)
        if ok.any():
            out.append((len(g) // n, (D * W)[ok].mean(), W[ok].mean()))
    return np.array(out)


def rng95(C: np.ndarray, f, even: bool, reps: int = 4000) -> str:
    """f(R, P) on the day averages, with a range."""
    w = np.ones(len(C)) if even else C[:, 0]
    i = np.random.default_rng(11).integers(0, len(C), (reps, len(C)))
    W = w[i].sum(1)
    b = f((w * C[:, 1])[i].sum(1) / W, (w * C[:, 2])[i].sum(1) / W)
    lo, hi = np.percentile(b, [2.5, 97.5])
    return f"{f(w @ C[:, 1] / w.sum(), w @ C[:, 2] / w.sum()):+5.0%} [{lo:+.0%}, {hi:+.0%}]"


def boost(b):
    return lambda R, P: (1 + b) * R - b * P - 1


def refund(c):
    return lambda R, P: R - 1 + c * (1 - P)


def bonus(R, P):
    return R - P


def within(legs, lo, hi, seasons=SEASONS):
    return [r for r in legs if lo <= r["price"] <= hi and r["season"] in seasons]


def offers() -> None:
    L = load()
    print(f"{SPORT}: bonus bet on one +200 to +299 leg, share of its size kept")
    for lab, ss in SETS:
        C = cells(within(L, 200, 299, ss), 1)
        print(f"   {lab:<20} {rng95(C, bonus, False)} on {int(C[:, 0].sum())} legs | one a day {rng95(C, bonus, True)}")
    three = ((-150, 150, 3), 5)
    for name, (lo, hi, n), total, f in (
            ("no boost, 3 legs", *((-150, 150, 3), 2), boost(0)), ("30%, 3 legs, +100", *((-150, 150, 3), 2), boost(.3)),
            ("no boost, 3 legs, +400", *three, boost(0)), ("30%, 3 legs, +400", *three, boost(.3)), ("50%, 3 legs, +400", *three, boost(.5)),
            ("50%, one +200 to +299 leg", *((200, 299, 1), 1), boost(.5)), ("30%, one +200 to +299 leg", *((200, 299, 1), 1), boost(.3)),
            ("refund at 64%, 3 legs, +400", *three, refund(.64)), ("refund at 50%, 3 legs, +400", *three, refund(.5))):
        print(f"\n{name}, legs {lo} to +{hi}")
        for lab, ss in SETS + (("2026", (2026,)), ("2027", (2027,))):
            C = cells(within(L, lo, hi, ss), n, total)
            print(f"   {lab:<20} by games {rng95(C, f, False):<22} | one a day {rng95(C, f, True):<22} | {int(C[:, 0].sum())} tickets, {len(C)} days, cashed {C[:, 0] @ C[:, 2] / C[:, 0].sum():.1%}")
    O = load("open")
    print("\nDraftKings opening prices, 2026-27")
    for b, t in ((.3, 2), (.5, 5)):
        C = cells(within(O, -150, 150), 3, t)
        print(f"   {b:.0%}, 3 legs, {100 * (t - 1):+d}: by games {rng95(C, boost(b), False)} | one a day {rng95(C, boost(b), True)} | {int(C[:, 0].sum())} tickets")


def ranges() -> None:
    L = load()
    print(f"{SPORT}: 3 legs in each range; by games; 2018-21 to choose, later seasons to check")
    for b, t in ((.3, 2), (.5, 5)):
        print(f" {b:.0%} boost, {100 * (t - 1):+d} or longer")
        for lo, hi in ((-300, -150), (-200, -110), (-150, -100), (-150, 150), (-110, 150), (100, 150), (100, 200), (150, 300)):
            row = []
            for ss in (SEASONS[:4], SEASONS[4:], SEASONS):
                C = cells(within(L, lo, hi, ss), 3, t)
                row.append(f"{rng95(C, boost(b), False):<22} {int(C[:, 0].sum()):>5}" if len(C) > 20 else f"{'too few':<28}")
            print(f"   {lo:>5} to {hi:>+5}: " + " | ".join(row))


def favorites() -> None:
    L = load()
    f = lambda x: f"{np.mean(x):+.1%} +/-{1.96 * np.std(x) / len(x) ** .5:.1%} ({len(x)})" if len(x) else "none"  # noqa: E731
    F = within(L, -150, -110, (2026, 2027))
    F = [r for r in F if r["other"] > r["price"]]  # the true favorite; no -110 against -110
    other = {(r["game"], r["home"]): r for r in L}
    print(f"{SPORT}, DraftKings favorites of -150 to -110")
    for lab, R in (("all", F), ("2026", [r for r in F if r["season"] == 2026]), ("2027", [r for r in F if r["season"] == 2027]),
                   ("home", [r for r in F if r["home"]]), ("away", [r for r in F if not r["home"]]),
                   ("spread agrees, no flag", [r for r in F if r["spread"] is not None and r["spread"] < 0 and not r["row"]["line_flag"]])):
        q = np.array([fair(r["price"], r["other"], True) for r in R])
        w = np.array([r["won"] for r in R])
        z = (w - q).sum() / (q * (1 - q)).sum() ** .5
        dog = [other[r["game"], not r["home"]] for r in R]
        print(f"  {lab:<26} return {f([r['d'] * r['won'] - 1 for r in R])}, won {w.mean():.1%}, fair {q.mean():.1%}, z {z:+.1f} | the underdog in the same games {f([r['d'] * r['won'] - 1 for r in dog])}")
    print("  opened as the same favorite? moved toward / away / flipped, return at the close:")
    mv = defaultdict(list)
    for r in F:
        o = r["all"][0 if r["home"] else 1], r["all"][1 if r["home"] else 0]
        if None in o:
            continue
        a, b = fair(*o, True), fair(r["price"], r["other"], True)
        mv["flipped" if a < .5 else "toward" if b > a + .005 else "away" if b < a - .005 else "still"].append(r["d"] * r["won"] - 1)
    print("    " + " | ".join(f"{k} {f(v)}" for k, v in sorted(mv.items())))
    # Is the closing price sharper than the opener, as a real close is? And is it a live price? A live price would sit nearer the result than a close can.
    for lab, ss in (("2026-27", (2026, 2027)), ("2027", (2027,))):
        R = [r for r in L if r["season"] in ss and r["home"] and r["all"][0] and r["all"][1]]
        w = np.array([r["won"] for r in R])
        ll = lambda p: -np.mean(w * np.log(p) + (1 - w) * np.log(1 - p))  # noqa: E731,B023
        c = np.array([fair(r["price"], r["other"], True) for r in R])
        o = np.array([fair(r["all"][0], r["all"][1], True) for r in R])
        print(f"  {lab}: log loss close {ll(c):.4f}, open {ll(o):.4f}, {len(R)} games")
    # Same games on the spread, and the moneyline against the spread it closed with
    A = [r for r in L if r["season"] >= 2026 and r["spread"] is not None]
    far = defaultdict(list)
    for r in A:
        if r["price"] < r["other"]:
            far[r["spread"]].append(fair(r["price"], r["other"], True))
    odd = [r for r in A if r["price"] < r["other"] and abs(fair(r["price"], r["other"], True) - np.median(far[r["spread"]])) > .04 and len(far[r["spread"]]) >= 20 and r["spread"] > -12]
    print(f"  moneyline more than 4 points from the usual one at its spread: {len(odd)} of {sum(r['price'] < r['other'] and r['spread'] > -12 for r in A)} games")
    # The desk's own record, 2027: the last spread it saw before tipoff against the logged close, for these games
    close = {r["game"]: r["spread"] for r in F if r["season"] == 2027 and r["home"] and r["spread"] is not None}
    close |= {r["game"]: -r["spread"] for r in F if r["season"] == 2027 and not r["home"] and r["spread"] is not None}
    gap = []
    for q in sorted((ROOT / "data/snapshots").glob("*.json")):
        for gid, g in json.loads(q.read_text())["games"].items():
            h = [x for x in (g.get("lines") or {}).get("history") or [] if x["at"] < g["tipoff"] and x.get("home_spread") is not None]
            if gid in close and h:
                gap.append(abs(h[-1]["home_spread"] - close[gid]))
    if gap:
        print(f"  the desk's last pre-game spread against the logged close, 2027: same in {np.mean(np.array(gap) == 0):.0%} of {len(gap)}, within a point in {np.mean(np.array(gap) <= 1):.0%}, furthest {max(gap)}")
    # How often would luck alone make some band of 12 look this bad in one of the two DraftKings seasons?
    edges = (-9999999, -1000, -500, -300, -200, -150, -110, 110, 150, 200, 300, 500, 9999999)
    D = [r for r in L if r["season"] >= 2026 and r["home"]]
    side = [(np.searchsorted(edges, r["price"], "right") + 100 * r["season"], np.searchsorted(edges, r["other"], "right") + 100 * r["season"], fair(r["price"], r["other"], True)) for r in D]
    A1, A2, q = (np.array(x) for x in zip(*side))
    keys = [k for k in np.unique(np.r_[A1, A2]) if (A1 == k).sum() + (A2 == k).sum() >= 100]
    sd = np.array([((q * (1 - q))[A1 == k].sum() + (q * (1 - q))[A2 == k].sum()) ** .5 for k in keys])
    rng = np.random.default_rng(3)
    def worst(w):
        e = w - q
        return np.min(np.array([e[A1 == k].sum() - e[A2 == k].sum() for k in keys]) / sd)
    real = worst(np.array([r["won"] for r in D]))
    print(f"  worst z of {len(keys)} band and season groups with 100+ legs: {real:.1f}; luck alone gives one this bad {np.mean([worst((rng.random(len(q)) < q) * 1.) <= real for _ in range(2000)]):.0%} of the time")
    print("  3-leg tickets at DraftKings by side, 30% / 50% boost, by games:")
    for lab, lo, hi in (("favorites -150 to -110", -150, -110), ("underdogs +100 to +150", 100, 150), ("either side", -150, 150)):
        C = cells(within(L, lo, hi, (2026, 2027)), 3)
        print(f"    {lab:<24} {rng95(C, boost(.3), False)} / {rng95(C, boost(.5), False)} | {int(C[:, 0].sum())} tickets")
    # Every group of near-even legs, to see whether this one stands out
    print("  the same band by group:", " | ".join(f"{lab} {f([r['d'] * r['won'] - 1 for r in within(L, -150, -110, ss)])}" for lab, ss in SETS))
    print("  +100 to +150 by group: ", " | ".join(f"{lab} {f([r['d'] * r['won'] - 1 for r in within(L, 100, 150, ss)])}" for lab, ss in SETS))


def even_games(lo: int = -150, hi: int = 150) -> list[tuple]:
    """(day, d1, d2) for every DraftKings game with both sides from lo to hi."""
    L = within(load(), lo, hi, (2026, 2027))
    both = defaultdict(list)
    for r in L:
        both[r["day"], r["game"]].append(r["d"])
    return [(k[0], *v) for k, v in both.items() if len(v) == 2]


def proof() -> None:
    """Choose each side by a draw weighted by its price (chance = its share of the two implied chances). Then a leg returns 1 / (1 + cut)
    WHOEVER wins, so the worth of the ticket needs no fair chance: only its win chance P moves it, and P has a hard ceiling."""
    G = even_games()
    a, b = np.array([(1 / x, 1 / y) for _, x, y in G]).T
    O = a + b
    top = np.maximum(a, b) / O
    typical = (a * a + b * b) / O / O  # win chance of a leg drawn this way, if the even split is right
    R, P, H = (1 / O).mean(), typical.mean(), top.mean()
    print(f"{SPORT}: {len(G)} DraftKings games with both sides from -150 to +150; the two chances add to {O.mean():.1%} (middle 90% {np.percentile(O, 5):.1%} to {np.percentile(O, 95):.1%})")
    every = {r["day"] for r in load() if r["season"] >= 2026}
    for lo, hi in ((-150, 150), (-200, 200), (-300, 300)):  # how often can the ticket be built, and does a wider range cost much?
        W, n = even_games(lo, hi), defaultdict(int)
        for d, _, _ in W:
            n[d] += 1
        x, y = np.array([(1 / u, 1 / v) for _, u, v in W]).T
        o = x + y
        r, p, h = (1 / o).mean() ** 3, ((x * x + y * y) / o / o).mean() ** 3, (np.maximum(x, y) / o).mean() ** 3
        print(f"   both sides {lo} to {hi:+}: 3+ games on {sum(v >= 3 for v in n.values())} of {len(every)} days; 30% on 3 legs {boost(.3)(r, p):+.1%} (at least {boost(.3)(r, h):+.1%})")
    print("   worth if the drawn side wins as often as its price says / if the favorite won every time (the ceiling on P)")
    for name, k, f in (("30%, 1 leg", 1, boost(.3)), ("50%, 1 leg", 1, boost(.5)), ("100%, 1 leg", 1, boost(1)), ("30%, 3 legs", 3, boost(.3)), ("50%, 3 legs", 3, boost(.5)),
                       ("20%, 3 legs", 3, boost(.2)), ("30%, 4 legs", 4, boost(.3)), ("refund at 64%, 3 legs", 3, refund(.64)), ("refund at 45%, 3 legs", 3, refund(.45)), ("bonus bet, 1 leg", 1, bonus)):
        print(f"      {name:<24} {f(R ** k, P ** k):+.1%} / {f(R ** k, H ** k):+.1%}")
    print("   the same by how much the two chances add to:")
    for o in (1.03, 1.045, 1.06, 1.07, 1.08, 1.10):
        print(f"      {o:.1%}: " + ", ".join(f"{t} {f(o ** -k, P ** k):+.1%}" for t, k, f in (("30% x 1", 1, boost(.3)), ("30% x 3", 3, boost(.3)), ("50% x 3", 3, boost(.5)), ("refund x 3", 3, refund(.64)))))


def dollars() -> None:
    """One offer a day at $10, $25 or $50. Sides drawn as in `proof` from real DraftKings prices; a side wins at its even-split chance."""
    byday = defaultdict(list)
    for d, x, y in even_games():
        byday[d].append((x, y))
    days = [np.array(v) for v in byday.values() if len(v) >= 3]
    rng = np.random.default_rng(5)
    N, reps = 30000, 40000

    def draw(k):
        D, P = np.ones(N), np.ones(N)
        for t in range(N):
            g = days[rng.integers(len(days))]
            for x, y in g[rng.choice(len(g), k, replace=False)]:
                q = (1 / x) / (1 / x + 1 / y)
                h = rng.random() < q
                D[t] *= x if h else y
                P[t] *= q if h else 1 - q
        return D, P
    T = {1: draw(1), 3: draw(3)}
    print(f"{SPORT}: the refund is spent on a +250 leg that wins 25.6% (64% of its size)")
    for name, k, total, kind, b in (("30%, 3 legs", 3, 0, "boost", .3), ("50%, 3 legs, +400", 3, 5, "boost", .5), ("30%, 1 near-even leg", 1, 0, "boost", .3),
                                    ("50%, 1 near-even leg", 1, 0, "boost", .5), ("refund, 3 legs, +400", 3, 5, "refund", 0)):
        D, P = T[k]
        D, P = D[D >= total], P[D >= total]
        def play(n):
            i = rng.integers(0, len(D), (reps, n))  # noqa: B023
            w = rng.random((reps, n)) < P[i]  # noqa: B023
            lose = 2.5 * (rng.random((reps, n)) < .256) if kind == "refund" else 0.  # noqa: B023
            return (np.where(w, 1 + (1 + b) * (D[i] - 1), lose) - 1).sum(1)  # noqa: B023
        ev = float((P * (1 + (1 + b) * (D - 1)) + (1 - P) * (.64 if kind == "refund" else 0) - 1).mean())
        line = f"  {name:<22} wins {P.mean():.0%}, worth {ev:+.1%}: 30 bets at $10/$25/$50 " + "/".join(f"{30 * s * ev:+.0f}" for s in (10, 25, 50))
        for n in (30, 100):
            x = play(n)
            line += f" | after {n}: behind {np.mean(x < 0):.0%}, middle 90% at $25 {25 * np.percentile(x, 5):+.0f} to {25 * np.percentile(x, 95):+.0f}"
        print(line)


if __name__ == "__main__":
    {"offers": offers, "ranges": ranges, "favorites": favorites, "proof": proof, "dollars": dollars}[(sys.argv[1:] or ["offers"])[0]]()
