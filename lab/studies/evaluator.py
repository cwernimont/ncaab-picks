"""Can the evaluator (quant/betting/evaluator.py) tell a good rule from a bad one? Pre-registered in lab/IDEAS.md. The same file in both desks.

    python -m lab.studies.evaluator fit            # its prior, from random rules on the first DraftKings season only
    python -m lab.studies.evaluator [--publish]    # the tests, on the season after
    python -m lab.studies.evaluator fakes          # test 1 alone, for a new version; saved with the rest

Random rules stand in for our ideas: a side, and one or two conditions on what is known when the line opens (the number, the price, the
day, how far our model sits from the line). Nobody picked them, so nothing about them flatters the evaluator.
"""
import json
import math
import random
import sys
from collections import defaultdict
from datetime import date

import numpy as np

from lab.studies import predicted_move as PM
from lab.studies.clv_value import SIDES, pct, value
from quant import config as C
from quant.betting import evaluator as EV, shadow

RULES, FIT, TEST, SEED = 2000, 2026, 2027, 1229


def games() -> list[dict]:
    if C.SPORT == "ncaab":
        from lab.studies import confidence
        return confidence.games()[0]
    r = PM.games()
    return r[0] if isinstance(r, tuple) else r


def facts(g: dict) -> dict[str, float]:
    """What a rule may look at, all of it known at the opener."""
    o, d, out = g["open"], date.fromisoformat(g["date"]), {}
    s, t = o.get("home_spread"), o.get("total")
    if s is not None:
        out |= {"line": s, "size": abs(s), "lean": PM.lean(o, "spread")}
    if t is not None:
        out |= {"total": t, "total_lean": PM.lean(o, "total")}
    for m in ("spread", "total"):
        parts = g["gaps"].get(m)
        if parts:
            out |= {f"{m}_gap": float(sum(parts)), f"{m}_gap0": float(parts[0])}
    return out | {"weekday": d.weekday(), "month": (d.month - 10) % 12, "coin": random.Random(g["game_id"]).random()}


def table(gs: list[dict], market: str):
    """Every game's two sides: season, day number, facts, return after the cut against the close, real return, real return at the close."""
    F, rows, day = [], [], []
    names = sorted({k for g in gs for k in facts(g)})
    for g in gs:
        n = [shadow.side_line(g["open"], market, s) for s in SIDES[market]]
        if None in n or g["close"].get(PM.KEY[market]) is None:
            continue
        v = [value(g, market, s, x, shadow.side_price(g["open"], s)) for s, x in zip(SIDES[market], n)]
        if not all(v) or any(x["exp"] is None for x in v):
            continue
        f = facts(g)
        F.append([f.get(k, np.nan) for k in names])
        rows.append([g["season"], *(x["exp"] for x in v), *(x["real"] for x in v), *(x["close_real"] for x in v)])
        day.append(g["date"])
    return names, np.array(F), np.array(rows, dtype=float), np.array(day)


def draw(tables: dict, count: int = RULES, seed: int = SEED) -> list[dict]:
    """`count` random rules with 40+ bets in each season. Their thresholds are quantiles of the first season."""
    rng, out = np.random.default_rng(seed), []
    while len(out) < count:
        m = ("spread", "total")[rng.integers(2)]
        names, F, R, day = tables[m]
        first, on = R[:, 0] == FIT, np.ones(len(R), bool)
        for j in rng.choice(len(names), rng.integers(1, 3), replace=False):
            x = F[:, j]
            cut = np.nanquantile(x[first], rng.uniform(.05, .95))
            on &= (x >= cut) if rng.random() < .5 else (x <= cut)
        if min((on & (R[:, 0] == y)).sum() for y in (FIT, TEST)) < 40:
            continue
        side = int(rng.integers(2))
        out.append({"market": m, "side": side, "on": on})
    return out


def seen(rule: dict, tables: dict, mask, col: int):
    """`evidence` of a rule's bets among `mask`. col 1: against the close, 3: real, 5: real at the close."""
    _, _, R, day = tables[rule["market"]]
    ix = np.flatnonzero(rule["on"] & mask)
    return EV.evidence([(day[i], R[i, col + rule["side"]]) for i in ix])


def fit(tables: dict, rules: list[dict]) -> dict:
    """mean, spread and drift of random rules, from the two halves of the first season."""
    out = {}
    for name, col in (("open", 1), ("close", 5)):
        a, b, err = [], [], []
        for r in rules:
            _, _, R, day = tables[r["market"]]
            mid = np.median(np.array([date.fromisoformat(d).toordinal() for d in day[R[:, 0] == FIT]]))
            early = np.array([date.fromisoformat(d).toordinal() for d in day]) <= mid
            x, y = seen(r, tables, (R[:, 0] == FIT) & early, col), seen(r, tables, (R[:, 0] == FIT) & ~early, col)
            if x and y and min(x[0], y[0]) >= 15:
                a.append(x[1]), b.append(y[1]), err.append((x[2] ** 2 + y[2] ** 2) / 2)
        a, b = np.array(a), np.array(b)
        shared = max(0.0, float(np.cov(a, b)[0, 1]))
        own = max(0.0, float((a.var() + b.var()) / 2 - shared - np.mean(err)))
        out[name] = {"mean": round(float((a.mean() + b.mean()) / 2), 4), "spread": round(max(.01, math.sqrt(shared)), 4), "drift": round(max(.005, math.sqrt(own)), 4)}
        print(f"  {name}: {len(a)} rules, mean {out[name]['mean']:+.2%}, lasting spread {math.sqrt(shared):.2%}, season's own {math.sqrt(own):.2%} -> {out[name]}")
    sd = np.concatenate([tables[m][2][tables[m][2][:, 0] == FIT][:, 1:3].ravel() for m in tables]).std()
    print(f"  one bet's return against the close has an SD of {sd:.1%}")
    return out


def fakes() -> dict:
    print(f"\n1. Made-up rules with a known return, version {C.EVALUATOR['version']}")
    out = {}
    for entry in ("open", "close"):
        for past in (0, 500):
            k = EV.check(sims=4000, past=past, entry=entry)
            print(f"  bets the {entry}, {past} past bets: no edge ({C.EVALUATOR['no_edge']:+.1%}) ever called keep {k['fooled']:.1%}, break-even ever called keep {k['even']:.1%}, "
                  f"real edge ({C.EVALUATOR['real_edge']:+.1%}) ever called drop {k['missed']:.1%}, called keep {k['found']:.1%} (typically after {k['needs']} bets)  {'PASSES' if k['ok'] else 'FAILS'}")
            out[f"{entry}-{past}"] = k
    return out


def main() -> None:
    if "fakes" in sys.argv:
        doc = json.loads(C.EVALUATOR_TESTS.read_text()) | {"fakes": fakes(), "fakes_version": C.EVALUATOR["version"]}
        C.EVALUATOR_TESTS.write_text(json.dumps(doc, indent=1) + "\n")
        return
    gs = sorted(games(), key=lambda g: (g["date"], g["game_id"]))
    tables = {m: table(gs, m) for m in ("spread", "total")}
    rules = draw(tables)
    print(f"{len(gs)} games, {len(rules)} random rules")
    if "fit" in sys.argv:
        fit(tables, rules)
        return
    doc = {"made": gs[-1]["date"], "rules": len(rules), "version": C.EVALUATOR["version"], "fakes": fakes(), "fakes_version": C.EVALUATOR["version"]}

    print(f"\n2. Random real rules: judged on {FIT}, followed in {TEST}")
    groups, right = defaultdict(list), defaultdict(list)
    for r in rules:
        _, _, R, day = tables[r["market"]]
        v = EV.verdict(seen(r, tables, R[:, 0] == FIT, 1), None)
        later = seen(r, tables, R[:, 0] == TEST, 1)
        groups[v["verdict"]].append(r)
        right[v["verdict"]].append((v["likely"], later[1], v["chance"]))
    means = {}
    for name in ("keep", "watch", "drop"):
        rs = groups[name]
        if not rs:
            print(f"  {name:<6}    0 rules")
            continue
        # every rule weighs the same; whole days are resampled, the same days for every group
        means[name] = by_day(rs, tables)
        x = np.array(right[name])
        print(f"  {name:<6}{len(rs):>5} rules  expected {x[:, 0].mean():+.1%}, then really {pct(ci(means[name]))} a bet; paid afterwards {np.mean(x[:, 1] > 0):.0%} of the time (said {x[:, 2].mean():.0%})")
        doc.setdefault("groups", {})[name] = {"rules": len(rs), "said": round(float(x[:, 2].mean()), 3), "paid": round(float(np.mean(x[:, 1] > 0)), 3),
                                              "worth": round(ci(means[name])[0], 4), "lo": round(ci(means[name])[1], 4), "hi": round(ci(means[name])[2], 4)}
    if min(len(groups["keep"]), len(groups["drop"])) >= 10:
        gap = ci([a - b for a, b in zip(means["keep"], means["drop"])])
        ok = gap[1] > 0 and ci(means["keep"])[0] > 0
        print(f"  keep beats drop by {pct(gap)}: {'PASSES' if ok else 'FAILS'}")
        doc["groups"]["gap"] = {"worth": round(gap[0], 4), "lo": round(gap[1], 4), "hi": round(gap[2], 4), "ok": ok}
    else:
        print("  fewer than 10 keeps or drops: no answer")

    print("\n3. Does beating the close go with profit? Real return on expected return, every opener bet")
    for m in tables:
        _, _, R, day = tables[m]
        x, y, dd = R[:, 1:3].ravel(), R[:, 3:5].ravel(), np.repeat(day, 2)
        s = slope(x, y, dd)
        hi = x > .02
        print(f"  {m:<7} {pct_plain(s)} of each expected dollar shows up ({len(x)} bets); expected above 2%: {hi.sum()} bets, expected {x[hi].mean():+.1%}, real {y[hi].mean():+.1%}  {'PASSES' if s[1] > 0 else 'FAILS'}")
        doc.setdefault("profit", {})[m] = {"slope": round(s[0], 2), "lo": round(s[1], 2), "hi": round(s[2], 2), "ok": s[1] > 0}
    doc["own"] = own_rules()
    if "--publish" in sys.argv:
        C.EVALUATOR_TESTS.write_text(json.dumps(doc, indent=1) + "\n")
        if C.SPORT == "ncaab":
            publish_past(gs)


def own_rules() -> dict:
    """Our own rules, judged on 2025-26 and followed in 2026-27, from the published replay. Shown only: some were found on these seasons."""
    print("\n4. Our own rules, the same way (shown only: some were found on these seasons)")
    doc, groups = json.loads(C.SHADOW_REPLAY.read_text())["rules"], defaultdict(list)
    for r in shadow.RULES:
        q = (doc.get(r.id) or {}).get("by_season") or {}
        then, later = (EV.from_replay(q.get(str(y)), r.entry) for y in (FIT, TEST))
        if then and later and later[0] >= 20:
            v = EV.verdict(then, None, r.entry)["verdict"]
            groups[v].append(later)
            print(f"  {v:<6}{r.id:<34}{r.entry:<8} {then[1]:+.1%} on {then[0]}, then {later[1]:+.1%} on {later[0]}")
    out = {}
    for v, xs in groups.items():
        n = sum(x[0] for x in xs)
        out[v] = {"rules": len(xs), "n": n, "worth": round(sum(x[0] * x[1] for x in xs) / n, 4), "paid": sum(x[1] > 0 for x in xs)}
        print(f"  {v:<6}{len(xs)} rules: {out[v]['worth']:+.1%} a bet on {n} afterwards, {out[v]['paid']} of them above zero")
    return out


def by_day(rs: list[dict], tables: dict, sims: int = 1000) -> list[float]:
    """The group's average return in the test season under each resampling of its days; the first is the real one."""
    days = sorted({d for m in tables for d in tables[m][3][tables[m][2][:, 0] == TEST]})
    at = {d: i for i, d in enumerate(days)}
    S, K = np.zeros((len(rs), len(days))), np.zeros((len(rs), len(days)))
    for k, r in enumerate(rs):
        _, _, R, day = tables[r["market"]]
        ix = np.flatnonzero(r["on"] & (R[:, 0] == TEST))
        d = np.array([at[x] for x in day[ix]])
        np.add.at(S[k], d, R[ix, 1 + r["side"]])
        np.add.at(K[k], d, 1)
    rng, out = np.random.default_rng(1222), [float((S.sum(1) / K.sum(1)).mean())]
    for _ in range(sims):
        w = np.bincount(rng.integers(0, len(days), len(days)), minlength=len(days))
        n = K @ w
        out.append(float(((S @ w)[n > 0] / n[n > 0]).mean()))
    return out


def ci(xs: list[float]) -> tuple[float, float, float]:
    s = sorted(xs[1:])
    return xs[0], s[int(.025 * len(s))], s[int(.975 * len(s))]


def slope(x, y, day, sims: int = 1000) -> tuple[float, float, float]:
    """Least-squares slope of y on x and its 95% range, whole days resampled."""
    _, d = np.unique(day, return_inverse=True)
    k = d.max() + 1
    parts = [np.bincount(d, v, k) for v in (np.ones_like(x), x, y, x * x, x * y)]

    def at(w):
        n, sx, sy, sxx, sxy = (p @ w for p in parts)
        return (n * sxy - sx * sy) / (n * sxx - sx * sx)
    rng = np.random.default_rng(1222)
    return ci([float(at(np.ones(k)))] + [float(at(np.bincount(rng.integers(0, k, k), minlength=k))) for _ in range(sims)])


def pct_plain(s) -> str:
    return f"{s[0]:.0%} [{s[1]:.0%}, {s[2]:.0%}]"


def publish_past(gs: list[dict]) -> None:
    """Past seasons of the rules that have no replay, walk-forward: the two repeat-move rules and the higher-confidence bets."""
    from lab.studies import confidence
    out, high = {}, []
    for m in ("spread", "total"):
        P = confidence.predicted(gs, m)
        out[f"repeat-move-{m}-open"] = EV.evidence([(p["date"], p["exp"]) for p in P if p["pred"] > 0])
        high += [(p["date"], p["exp"]) for p in P if p["pred"] > C.CONFIDENT_CUT]
    out["confident"] = EV.evidence(high)
    C.EVALUATOR_PAST.write_text(json.dumps({k: [v[0], round(v[1], 5), round(v[2], 5)] for k, v in out.items()}, indent=1) + "\n")


if __name__ == "__main__":
    main()
