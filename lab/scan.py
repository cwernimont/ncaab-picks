"""The outlier scanner: test every statistic (and odd pairs of them) as a betting rule.

For each feature and target (cover / over, at the close or the open):
  1. On the EXPLORE seasons, find the best simple rule: "when the feature is in its
     top (or bottom) 20%, bet home (or away / over / under)".
  2. Grade that exact rule, same threshold and side, on the HOLDOUT seasons it never saw.
  3. Correct the explore p-values for how many rules were tried (Benjamini-Hochberg),
     so luck doesn't get reported as signal.

Every rule that wins on explore is reported as a positive outlier, however strange,
with its label:  HOLDS (won on holdout too)  ·  FADES (didn't)  ·  THIN (holdout too small).

    python -m lab.scan                       # all features, all targets
    python -m lab.scan --target cover --pairs 30   # plus products of the top-30 features
    python -m lab.scan --holdout 2026 2027

Writes lab/out/scan_<target>.csv. Break-even at -110 is 52.38%.
"""
import argparse
import csv
import math
from pathlib import Path

from lab.features import FEATURES, OUT, table

BREAK_EVEN = 110 / 210
SIDES = {"cover": ("home", "away"), "cover_open": ("home", "away"), "over": ("over", "under"), "over_open": ("over", "under")}


def _quantile(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, int(q * len(s))))]


def _z(w: int, n: int) -> float:
    return (w - n * 0.5) / math.sqrt(n * 0.25) if n else 0.0


def _p(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2)) / 2 if z > 0 else 1.0  # one-sided


def _grade(rows, get, target, lo, hi, first_side) -> tuple[int, int]:
    w = n = 0
    for r in rows:
        x, y = get(r), r[target]
        if x is None or y is None or y == 0 or not (lo <= x <= hi):
            continue
        n += 1
        w += (y > 0) == first_side
    return w, n


def rule_search(name, get, explore, holdout, target, tail=0.2, min_n=150) -> dict | None:
    xs = [get(r) for r in explore if get(r) is not None and r[target] is not None]
    if len(xs) < min_n * 3:
        return None
    lo_cut, hi_cut = _quantile(xs, tail), _quantile(xs, 1 - tail)
    best = None
    for band, (lo, hi) in (("top 20%", (hi_cut, math.inf)), ("bottom 20%", (-math.inf, lo_cut))):
        for first_side in (True, False):
            w, n = _grade(explore, get, target, lo, hi, first_side)
            if n < min_n:
                continue
            z = _z(w, n)
            if best is None or z > best["z"]:
                best = {"band": band, "lo": lo, "hi": hi, "first_side": first_side, "w": w, "n": n, "z": z}
    if not best:
        return None
    hw, hn = _grade(holdout, get, target, best["lo"], best["hi"], best["first_side"])
    side = SIDES[target][0 if best["first_side"] else 1]
    cut = best["lo"] if best["band"].startswith("top") else best["hi"]
    return {"feature": name, "target": target,
            "rule": f"{name} {'>=' if best['band'].startswith('top') else '<='} {cut:.3g} -> bet {side}",
            "explore_n": best["n"], "explore_win": best["w"] / best["n"], "z": best["z"], "p": _p(best["z"]),
            "holdout_n": hn, "holdout_win": hw / hn if hn else None,
            "holdout_roi": (hw * (100 / 110) - (hn - hw)) / hn if hn else None}


def bh(results: list[dict]) -> None:
    """Benjamini-Hochberg q-values, counting every rule tried (4 per feature)."""
    m = len(results) * 4
    order = sorted(range(len(results)), key=lambda i: results[i]["p"])
    q_prev = 1.0
    for rank in range(len(order), 0, -1):
        i = order[rank - 1]
        q_prev = min(q_prev, results[i]["p"] * m / rank)
        results[i]["q"] = min(1.0, q_prev)


def label(r: dict) -> str:
    if r["holdout_n"] < 100:
        return "THIN"
    return "HOLDS" if r["holdout_win"] > BREAK_EVEN else "FADES"


def scan(rows, target, holdout_seasons, features=FEATURES, pairs=0) -> list[dict]:
    explore = [r for r in rows if r["season"] not in holdout_seasons]
    holdout = [r for r in rows if r["season"] in holdout_seasons]
    out = []
    for f in features:
        res = rule_search(f, lambda r, f=f: r.get(f), explore, holdout, target)
        if res:
            out.append(res)
    if pairs:
        top = [r["feature"] for r in sorted(out, key=lambda r: -r["z"])[:pairs]]
        stats = {}
        for f in top:  # standardize on explore so products are scale-free
            v = [r[f] for r in explore if r.get(f) is not None]
            mu = sum(v) / len(v)
            sd = (sum((x - mu) ** 2 for x in v) / len(v)) ** 0.5 or 1
            stats[f] = (mu, sd)
        for i, a in enumerate(top):
            for b in top[i + 1:]:
                (ma, sa), (mb, sb) = stats[a], stats[b]

                def get(r, a=a, b=b, ma=ma, sa=sa, mb=mb, sb=sb):
                    x, y = r.get(a), r.get(b)
                    return None if x is None or y is None else ((x - ma) / sa) * ((y - mb) / sb)
                res = rule_search(f"{a}*{b}", get, explore, holdout, target)
                if res:
                    out.append(res)
    bh(out)
    for r in out:
        r["label"] = label(r)
    return sorted(out, key=lambda r: -r["z"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", choices=list(SIDES), nargs="+", default=["cover", "over"])
    ap.add_argument("--holdout", type=int, nargs="+", default=[2026, 2027])
    ap.add_argument("--pairs", type=int, default=0, help="also scan products of the top-N features")
    ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args()
    rows = table()
    seasons = sorted({r["season"] for r in rows})
    print(f"{len(rows)} games with lines, seasons {seasons}; holdout {a.holdout}. Break-even 52.38%.")
    for target in a.target:
        res = scan(rows, target, set(a.holdout), pairs=a.pairs)
        OUT.mkdir(exist_ok=True)
        path = OUT / f"scan_{target}.csv"
        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(res[0]))
            w.writeheader()
            w.writerows(res)
        winners = [r for r in res if r["explore_win"] > BREAK_EVEN]
        holds = [r for r in winners if r["label"] == "HOLDS"]
        print(f"\n== {target}: {len(res)} rules tested, {len(winners)} beat break-even on explore, "
              f"{len(holds)} also on holdout  ({path})")
        for r in res[:a.top]:
            hw = f"{r['holdout_win']:.1%}" if r["holdout_win"] is not None else "  -  "
            print(f"  {r['label']:<5} {r['rule']:<58} explore {r['explore_win']:.1%} n={r['explore_n']:<5} "
                  f"q={r['q']:.2f}  holdout {hw} n={r['holdout_n']}")


if __name__ == "__main__":
    main()
