"""The outlier scanner: test every statistic (and odd pairs, levels and weighted blends of
them) as a betting rule.

For each feature and target (cover / over, at the close or the open):
  1. On the EXPLORE seasons, find the best simple rule: "when the feature is in its
     top (or bottom) 20%, bet home (or away / over / under)". Categorical features
     (conference, month x conference, weekday...) are tried level by level.
  2. Grade that exact rule, same threshold and side, on the HOLDOUT seasons it never saw,
     at the book's real prices when we have them (-110 otherwise).
  3. Correct the explore p-values for how many rules were tried (Benjamini-Hochberg),
     so luck doesn't get reported as signal.

Every rule that wins on explore is reported as a positive outlier, however strange,
with its label:  HOLDS (won on holdout, above break-even and above the side's base rate)
·  BASE (above break-even only because that side won more that season)  ·  FADES  ·  THIN (holdout < 100).
Placebo features (`pl_*`: name lengths, game-id hashes) go through the same mill; the
share of placebos that "hold" is the noise rate to judge everything else against.

    python -m lab.scan                                   # all features, cover + over
    python -m lab.scan --target cover over --pairs 30    # plus products of the top-30 features
    python -m lab.scan --composite                       # plus "outrageous weight" blends
    python -m lab.scan --explore 2015-2020 --holdout 2021 2022 2023 --tag era
    python -m lab.scan --board                           # both splits + lab/out/outliers.json

Writes lab/out/scan_<target>[_<tag>].csv. Break-even at -110 is 52.38%.
"""
import argparse
import csv
import json
import math

import numpy as np

from lab.features import CATEGORIES, FEATURES, OUT, table

BREAK_EVEN = 110 / 210
SIDES = {"cover": ("home", "away"), "cover_open": ("home", "away"), "over": ("over", "under"),
         "over_open": ("over", "under")}
PRICES = {"cover": ("px_home", "px_away"), "cover_open": ("px_home_open", "px_away_open"),
          "over": ("px_over", "px_under"), "over_open": ("px_over_open", "px_under_open")}
TAIL, MIN_N = 0.2, 150
# Built from the closing line: fine for bets at the close, lookahead for bets at the open
# (you can't know where the line will close when you bet the opener).
CLOSE_DERIVED = {"spread", "total", "abs_spread", "home_fav", "spread_move", "total_move", "skew_spread",
                 "skew_total", "spread_half", "total_half", "total_per_poss", "h_imp_vs_ppg", "a_imp_vs_ppg",
                 "total_vs_avgs", "spread_vs_margins", "abs_move_spread", "abs_move_total",
                 "c_spread_bucket", "c_total_bucket"}


def _col(rows, key) -> np.ndarray:
    return np.array([np.nan if r.get(key) is None else float(r[key]) for r in rows])


def _z(w, n):
    return (w - n * 0.5) / math.sqrt(n * 0.25) if n else 0.0


def _p(z):
    return math.erfc(abs(z) / math.sqrt(2)) / 2 if z > 0 else 1.0  # one-sided


def _payout(price: np.ndarray) -> np.ndarray:
    """Profit per unit staked on a win; -110 where the price is unknown."""
    p = np.where(np.isnan(price), -110.0, price)
    return np.where(p < 0, 100 / np.abs(p), p / 100)


class Data:
    """Rows split into explore / holdout, with targets and prices as arrays."""

    def __init__(self, rows, target, explore_seasons, holdout_seasons):
        season = _col(rows, "season")
        y = _col(rows, target)
        ok = ~np.isnan(y) & (y != 0)  # pushes are no bet
        self.ex = ok & np.isin(season, list(explore_seasons))
        self.ho = ok & np.isin(season, list(holdout_seasons))
        self.rows, self.target, self.season = rows, target, season
        self.first = y > 0  # home covered / went over
        a, b = PRICES[target]
        self.pay = (_payout(_col(rows, a)), _payout(_col(rows, b)))

    def grade(self, mask, first_side, part):
        m = mask & part
        n = int(m.sum())
        won = self.first[m] if first_side else ~self.first[m]
        w = int(won.sum())
        pay = self.pay[0 if first_side else 1][m]
        profit = float(np.where(won, pay, -1.0).sum())
        return w, n, (profit / n if n else None)


def _result(d: Data, name, rule, mask, first_side, tries) -> dict:
    w, n, _ = d.grade(mask, first_side, d.ex)
    hw, hn, roi = d.grade(mask, first_side, d.ho)
    z = _z(w, n)
    hz = (hw - hn * BREAK_EVEN) / math.sqrt(hn * 0.25) if hn else 0.0
    side = SIDES[d.target][0 if first_side else 1]
    by = {}
    for yr in np.unique(d.season[d.ho]):
        sw, sn, _ = d.grade(mask & (d.season == yr), first_side, d.ho)
        by[int(yr)] = f"{sw}-{sn - sw}"
    base = float(d.first[d.ho].mean()) if d.ho.any() else None
    base = base if first_side or base is None else 1 - base
    return {"holdout_base": base,
            "holdout_lift": (hw / hn - base) if hn and base is not None else None,
            "holdout_by_season": " ".join(f"{k}:{v}" for k, v in by.items()),"feature": name, "target": d.target, "rule": f"{rule} -> bet {side}", "side": side,
            "explore_n": n, "explore_win": w / n if n else None, "z": z, "p": _p(z), "tries": tries,
            "holdout_n": hn, "holdout_win": hw / hn if hn else None, "holdout_roi": roi,
            "holdout_p": _p(hz)}


def rule_search(d: Data, name: str, x: np.ndarray, tail=TAIL, min_n=MIN_N) -> dict | None:
    """Best top/bottom-tail rule for one numeric feature, chosen on explore only."""
    valid = d.ex & ~np.isnan(x)
    if valid.sum() < min_n * 3:
        return None
    xs = x[valid]
    lo, hi = np.quantile(xs, tail), np.quantile(xs, 1 - tail)
    best = None
    with np.errstate(invalid="ignore"):
        bands = (("top", x >= hi, f">= {hi:.3g}"), ("bottom", x <= lo, f"<= {lo:.3g}"))
    for band, mask, text in bands:
        n_ex = int((mask & d.ex).sum())
        if n_ex < min_n or n_ex > 0.6 * valid.sum():  # a "tail" that's most games isn't a tail
            continue
        for first_side in (True, False):
            w, n, _ = d.grade(mask, first_side, d.ex)
            z = _z(w, n)
            if best is None or z > best[0]:
                best = (z, band, mask, text, first_side)
    if not best:
        return None
    _, band, mask, text, first_side = best
    res = _result(d, name, f"{name} {text}", mask, first_side, tries=4)
    res["band"] = band
    return res


def category_search(d: Data, name: str, min_n=MIN_N) -> list[dict]:
    """Each level of a categorical feature as its own rule (best side on explore)."""
    vals = np.array([r.get(name) for r in d.rows], dtype=object)
    levels = {v for v in vals[d.ex] if v is not None}
    out = []
    for lv in sorted(levels):
        mask = vals == lv
        if (mask & d.ex).sum() < min_n:
            continue
        cands = [(_z(*d.grade(mask, s, d.ex)[:2]), s) for s in (True, False)]
        _, s = max(cands)
        res = _result(d, name, f"{name} = {lv}", mask, s, tries=2)
        res["band"] = f"={lv}"
        out.append(res)
    return out


def _standardize(x, ex):
    v = x[ex & ~np.isnan(x)]
    mu, sd = (v.mean(), v.std() or 1.0) if len(v) else (0.0, 1.0)
    return np.nan_to_num((x - mu) / sd)


def composites(d: Data, singles: list[dict], X: dict, k=10, draws=4000, seed=7) -> list[dict]:
    """'Outrageous weights': blends of the top-k features with wild weights, picked on explore.

    - wild:  best of `draws` random weight vectors from {-5..5} (heavy, odd, sign-flipping).
    - wild_top5_avg: the holdout average of the 5 best draws (how fast the luck wears off).
    - ols:   least-squares fit of the margin vs the line on the same k features (the sane one).
    - ridge_all: every numeric feature at once, ridge-penalized (kitchen sink).
    ols and ridge are fit leave-one-season-out on explore, so their explore numbers are honest;
    the wild blends' explore numbers are the best of thousands of tries and are not.
    """
    top = [r["feature"] for r in sorted(singles, key=lambda r: -r["z"]) if r["feature"] in X][:k]
    if len(top) < 3:
        return []
    Z = np.column_stack([_standardize(X[f], d.ex) for f in top])
    rng = np.random.default_rng(seed)
    grid = np.array([-5, -3, -2, -1, -0.5, 0, 0.5, 1, 2, 3, 5])
    W = rng.choice(grid, size=(Z.shape[1], draws))
    ex = d.ex
    scored = []
    for c in range(0, draws, 500):
        S = Z @ W[:, c:c + 500]
        hi = np.quantile(S[ex], 1 - TAIL, axis=0)
        lo = np.quantile(S[ex], TAIL, axis=0)
        f_ex = d.first[ex]
        for j in range(S.shape[1]):
            s = S[:, j]
            for band, mask in (("top", s >= hi[j]), ("bottom", s <= lo[j])):
                m = mask[ex]
                n = int(m.sum())
                if n < MIN_N or n > 0.6 * ex.sum():
                    continue
                w = int(f_ex[m].sum())
                for first_side, ww in ((True, w), (False, n - w)):
                    scored.append((_z(ww, n), c + j, band, first_side))
    scored.sort(reverse=True)
    out = []

    def describe(wv):
        return " + ".join(f"{w:g}*{f}" for w, f in zip(wv, top) if w)

    def as_rule(name, s, band, first_side, text, tries):
        hi_, lo_ = np.quantile(s[ex], 1 - TAIL), np.quantile(s[ex], TAIL)
        mask = s >= hi_ if band == "top" else s <= lo_
        res = _result(d, name, f"{text} [{band} 20%]", mask, first_side, tries)
        res["band"] = band
        return res

    z0, j0, band0, side0 = scored[0]
    best = as_rule("wild_blend", Z @ W[:, j0], band0, side0, describe(W[:, j0]), tries=4 * draws)
    out.append(best)
    seen, avg = set(), []
    for z, j, band, side in scored:
        if (j, band) in seen:
            continue
        seen.add((j, band))
        r = as_rule("wild", Z @ W[:, j], band, side, "", 1)
        avg.append(r)
        if len(avg) == 5:
            break
    hn = sum(r["holdout_n"] for r in avg)
    agg = {**best, "feature": "wild_top5_avg", "rule": "average of the 5 best wild blends",
           "explore_win": float(np.mean([r["explore_win"] for r in avg])),
           "holdout_win": sum(r["holdout_win"] * r["holdout_n"] for r in avg) / hn if hn else None,
           "holdout_roi": sum(r["holdout_roi"] * r["holdout_n"] for r in avg) / hn if hn else None,
           "holdout_n": hn // 5, "explore_n": int(np.mean([r["explore_n"] for r in avg]))}
    out.append(agg)
    # sane comparators, fit season-by-season out of sample on explore (so their explore
    # numbers aren't in-sample), refit on all of explore for the holdout
    y = np.array([r[d.target] if r.get(d.target) is not None else 0.0 for r in d.rows])
    yc = np.clip(y, -30, 30)
    season = _col(d.rows, "season")

    # folds: explore seasons, or the two date-halves when explore is a single season
    fold = season.copy()
    if len(np.unique(season[ex])) == 1:
        idx = np.flatnonzero(ex)
        fold[idx[len(idx) // 2:]] += 0.5

    def crossfit(A, fit):
        s = np.zeros(len(yc))
        for k in np.unique(fold[ex]):
            tr, te = ex & (fold != k), ex & (fold == k)
            s[te] = A[te] @ fit(A[tr], yc[tr])
        beta = fit(A[ex], yc[ex])
        s[~ex] = A[~ex] @ beta
        return s, beta

    def ols(A, t):
        return np.linalg.lstsq(np.column_stack([A, np.ones(len(A))]), t, rcond=None)[0][:-1]

    s, beta = crossfit(Z, ols)
    out.append(_best_band(d, "ols_blend", s, " + ".join(f"{b:.2f}*{f}" for b, f in zip(beta, top))))
    names = [f for f in X if (~np.isnan(X[f][ex])).mean() > 0.8]
    A = np.column_stack([_standardize(X[f], ex) for f in names])

    def ridge(A, t):
        lam = 50.0 * len(A) / 1000
        return np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ (t - t.mean()))

    s, beta = crossfit(A, ridge)
    lead = sorted(zip(beta, names), key=lambda t: -abs(t[0]))[:4]
    out.append(_best_band(d, "ridge_all", s,
                          f"ridge on {len(names)} features (biggest: "
                          + ", ".join(f"{b:+.2f} {n}" for b, n in lead) + ")"))
    return out


def _best_band(d: Data, name, s, text):
    hi, lo = np.quantile(s[d.ex], 1 - TAIL), np.quantile(s[d.ex], TAIL)
    best = None
    for band, mask in (("top", s >= hi), ("bottom", s <= lo)):
        for side in (True, False):
            z = _z(*d.grade(mask, side, d.ex)[:2])
            if best is None or z > best[0]:
                best = (z, band, mask, side)
    _, band, mask, side = best
    res = _result(d, name, f"{text} [{band} 20%]", mask, side, tries=4)
    res["band"] = band
    return res


def bh(results: list[dict]) -> None:
    """Benjamini-Hochberg q-values, counting every rule tried."""
    m = sum(r["tries"] for r in results)
    order = sorted(range(len(results)), key=lambda i: results[i]["p"])
    q_prev = 1.0
    for rank in range(len(order), 0, -1):
        i = order[rank - 1]
        q_prev = min(q_prev, results[i]["p"] * m / rank)
        results[i]["q"] = min(1.0, q_prev)


def label(r: dict) -> str:
    """THIN: under 100 holdout games. HOLDS: beat break-even AND the side's own holdout base
    rate (so 'bet away' in a season when away teams simply covered more doesn't count).
    BASE: beat break-even only because that side won more often that season. FADES: neither."""
    if r["holdout_n"] < 100:
        return "THIN"
    if r["holdout_win"] <= BREAK_EVEN:
        return "FADES"
    return "HOLDS" if (r.get("holdout_lift") or 0) > 0 else "BASE"


def scan(rows, target, holdout_seasons, explore_seasons=None, features=FEATURES, pairs=0,
         categories=CATEGORIES, composite=False) -> list[dict]:
    seasons = {r["season"] for r in rows}
    explore_seasons = set(explore_seasons or seasons - set(holdout_seasons))
    d = Data(rows, target, explore_seasons, holdout_seasons)
    if target.endswith("_open"):
        features = [f for f in features if f not in CLOSE_DERIVED]
        categories = [c for c in categories if c not in CLOSE_DERIVED]
    X = {f: _col(rows, f) for f in features}
    out = [res for f in features if (res := rule_search(d, f, X[f]))]
    for c in categories:
        out += category_search(d, c)
    if pairs:
        top = [r["feature"] for r in sorted(out, key=lambda r: -r["z"]) if r["feature"] in X][:pairs]
        Zs = {f: _standardize(X[f], d.ex) for f in top}
        for i, a in enumerate(top):
            for b in top[i + 1:]:
                x = Zs[a] * Zs[b]
                x[np.isnan(X[a]) | np.isnan(X[b])] = np.nan
                if res := rule_search(d, f"{a}*{b}", x):
                    out.append(res)
    if composite:
        singles = [r for r in out if r["feature"] in X]
        out += composites(d, singles, X)
    bh(out)
    for r in out:
        r["label"] = label(r)
    return sorted(out, key=lambda r: -r["z"])


def _seasons(spec: list[str]) -> list[int]:
    out = []
    for s in spec:
        a, _, b = str(s).partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


def write(res, target, tag=""):
    OUT.mkdir(exist_ok=True)
    path = OUT / f"scan_{target}{'_' + tag if tag else ''}.csv"
    keys = sorted({k for r in res for k in r}, key=lambda k: list(res[0]).index(k) if k in res[0] else 99)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(res)
    return path


def report(res, target, path, top):
    winners = [r for r in res if r["explore_win"] > BREAK_EVEN]
    holds = [r for r in winners if r["label"] == "HOLDS"]
    pl = [r for r in winners if r["feature"].startswith("pl_")]
    pl_h = [r for r in pl if r["label"] == "HOLDS"]
    print(f"\n== {target}: {len(res)} rules tested, {len(winners)} beat break-even on explore, "
          f"{len(holds)} also on holdout  ({path})")
    if winners:
        print(f"   noise check: {len(holds) / len(winners):.0%} of explore winners hold; "
              f"placebos {len(pl_h)}/{len(pl)}")
    for r in res[:top]:
        hw = f"{r['holdout_win']:.1%}" if r["holdout_win"] is not None else "  -  "
        roi = f"{r['holdout_roi']:+.1%}" if r["holdout_roi"] is not None else "  -  "
        print(f"  {r['label']:<5} {r['rule'][:70]:<70} explore {r['explore_win']:.1%} n={r['explore_n']:<5} "
              f"q={r['q']:.2f}  holdout {hw} n={r['holdout_n']:<5} roi {roi}")


def board(rows, targets, pairs, composite, top):
    """Split A (2015-23 -> 2026-27) and the era split B (2015-20 -> 2021-23) for closing
    lines; split C (2026 -> 2027) for opening lines and for market-shape features (moves,
    vig skew) that only exist from 2026, since older seasons have no opening line or prices.
    Everything lands in lab/out/outliers.json."""
    era = [r for r in rows if r["season"] <= 2023]
    recent = [r for r in rows if r["season"] >= 2026]
    merged = []
    for target in targets:
        if target.endswith("_open"):
            a = scan(recent, target, {2027}, {2026}, pairs=pairs, composite=composite)
            split = "C: 2026 -> 2027"
        else:
            a = scan(rows, target, {2026, 2027}, pairs=pairs, composite=composite)
            split = "A: 2015-23 -> 2026-27"
            seen = {r["feature"] for r in a}
            c = scan(recent, target, {2027}, {2026})
            report(c, target + " [2026 -> 2027]", write(c, target, "recent"), top)
            for r in c:  # market-shape features the long split couldn't see
                if r["feature"] not in seen:
                    r["split"] = "C: 2026 -> 2027"
                    a.append(r)
        report(a, target, write(a, target), top)
        b_by = {}
        if not target.endswith("_open") and era:
            b = scan(era, target, {2021, 2022, 2023}, set(range(2015, 2021)), pairs=pairs, composite=composite)
            report(b, target + " [era split]", write(b, target, "era"), top)
            b_by = {(r["feature"], r.get("band")): r for r in b}
            b_feat = {}
            for r in b:
                b_feat.setdefault(r["feature"], r)
        for r in a:
            if r["explore_win"] <= BREAK_EVEN:
                continue
            row = {"split": r.get("split", split)}
            row |= {k: r[k] for k in ("rule", "target", "explore_win", "explore_n", "holdout_win",
                                     "holdout_n", "holdout_roi", "q", "label", "holdout_p", "feature",
                                     "holdout_by_season", "holdout_base", "holdout_lift")}
            twin = b_by.get((r["feature"], r.get("band"))) if b_by and row["split"].startswith("A") else None
            if twin is None and b_by and row["split"].startswith("A") and not r["feature"].startswith("c_"):
                twin = b_feat.get(r["feature"])
            if twin:
                same = twin["side"] == r["side"] and twin.get("band") == r.get("band")
                row.update({"era_rule": twin["rule"], "era_explore_win": twin["explore_win"],
                            "era_holdout_win": twin["holdout_win"], "era_holdout_n": twin["holdout_n"],
                            "era_label": twin["label"], "era_same_direction": same,
                            "both_hold": same and r["label"] == "HOLDS" and twin["label"] == "HOLDS"
                            and twin["explore_win"] > BREAK_EVEN})
            merged.append(row)
    OUT.mkdir(exist_ok=True)
    (OUT / "outliers.json").write_text(json.dumps(merged, indent=1, default=float))
    both = [r for r in merged if r.get("both_hold")]
    print(f"\n{len(merged)} positive outliers on lab/out/outliers.json; {len(both)} hold on both splits:")
    for r in sorted(both, key=lambda r: -r["holdout_win"]):
        print(f"  {r['target']:<6} {r['rule'][:60]:<60} A {r['explore_win']:.1%}->{r['holdout_win']:.1%} "
              f"n={r['holdout_n']}  era {r['era_explore_win']:.1%}->{r['era_holdout_win']:.1%} n={r['era_holdout_n']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", choices=list(SIDES), nargs="+", default=["cover", "over"])
    ap.add_argument("--holdout", nargs="+", default=["2026", "2027"], help="seasons, e.g. 2026 2027 or 2021-2023")
    ap.add_argument("--explore", nargs="+", help="seasons (default: everything not in holdout)")
    ap.add_argument("--pairs", type=int, default=0, help="also scan products of the top-N features")
    ap.add_argument("--composite", action="store_true", help="also try outrageous-weight blends")
    ap.add_argument("--board", action="store_true", help="both splits, write lab/out/outliers.json")
    ap.add_argument("--tag", default="")
    ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args()
    rows = table()
    seasons = sorted({r["season"] for r in rows})
    print(f"{len(rows)} games with lines, seasons {seasons}. Break-even 52.38% at -110.")
    if a.board:
        return board(rows, a.target, a.pairs, a.composite, a.top)
    holdout = set(_seasons(a.holdout))
    explore = set(_seasons(a.explore)) if a.explore else None
    for target in a.target:
        res = scan(rows, target, holdout, explore, pairs=a.pairs, composite=a.composite)
        report(res, target, write(res, target, a.tag), a.top)


if __name__ == "__main__":
    main()
