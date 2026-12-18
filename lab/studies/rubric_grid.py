"""Rubric weights, walk-forward: do rubric-vs-power-rank disagreements cover? Issue #8.

    python -m lab.studies.rubric_grid             # presets, the walk-forward grid, the 2026-27 grade
    python -m lab.studies.rubric_grid --check     # verify the fast profiles against ratings.compute

The Rubric tab (web/js/views/rubric.js) ranks teams by a weighted blend of percentile
ranks of the four factors, shooting detail and résumé (SOS, WAB). lab/studies/rubric.py
grades one exported weighting on one season. This study does it for a grid of weightings
on every season, with each morning's profiles built from games before that day:

* ratings (AdjO/AdjD/tempo, barthag, power rank) come from the lab/studies/model_daily.py
  cache (our own ratings, current settings, as they stood that morning);
* four factors are season-to-date box-score sums, as ratings.four_factors computes them;
* SOS and WAB are recomputed from that morning's ratings, as ratings.compute does.

A game is graded when the rubric and the power rank disagree on who is better: back the
rubric's team against the close. Both teams need 5+ games (fixed before any run). Pre-2026
neutral-site consensus closes are skipped (lab/studies/spots.py spread_ok). Consensus seasons
are graded at -110, DraftKings 2026-27 at the real closing price.

Walk-forward: for season S, choose the weighting with the best cover rate on the seasons
with lines before S (2015 on; 2024-25 have no lines), at least 400 graded games; grade it on S.
2017-2023 is the explore read of the procedure; 2026-2027 (DraftKings) is the holdout,
graded once.
"""
import argparse
import itertools
import math
import pickle
from collections import defaultdict
from datetime import date

import numpy as np

from quant import config as C
from quant.data import gamelog, ratings as rt

from lab.studies.model_daily import OUT, season_days
from lab.studies.rubric import LOW, scores

SEASONS = (2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2026, 2027)
FACTORS = ("efg_o", "to_o", "orb_o", "ftr_o", "efg_d", "to_d", "orb_d", "ftr_d",
           "tp_o", "twp_o", "ft_o", "tp_d", "twp_d", "sos", "wab")
KIX = {k: i for i, k in enumerate(FACTORS)}
BOX = ("pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb", "to")
MIN_GAMES = 5
MIN_TRAIN = 400


# ---------- profiles ----------

def _pct(a, b):
    return round(100 * a / b, 1) if b else None


def day_profiles(season: int) -> dict[str, dict[str, dict]]:
    """{date: {team: {factor: value, rank, games}}} for every game day, from games before it."""
    cache = OUT / f"rubric-{season}-{_key(season)}.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    days = season_days(season)
    rows = sorted(gamelog.load(season), key=lambda r: r["date"])
    me = defaultdict(lambda: defaultdict(float))
    them = defaultdict(lambda: defaultdict(float))
    poss = defaultdict(float)
    hist = defaultdict(list)  # team -> [(opp, venue, won)]
    tot_pts = tot_poss = 0.0
    paces = []
    out = {}
    i = 0
    for d in sorted(days):
        while i < len(rows) and rows[i]["date"] < d:
            r = rows[i]
            p = (rt.possessions(r, "h") + rt.possessions(r, "a")) / 2
            tot_pts += r["h_pts"] + r["a_pts"]
            tot_poss += 2 * p
            paces.append(p * 40 / (40 + 5 * (r["periods"] - 2)))
            for s, o, team, opp, v in (("h", "a", r["home"], r["away"], 0 if r["neutral"] else 1),
                                       ("a", "h", r["away"], r["home"], 0 if r["neutral"] else -1)):
                for b in BOX:
                    me[team][b] += r[f"{s}_{b}"]
                    them[team][b] += r[f"{o}_{b}"]
                poss[team] += p
                hist[team].append((opp, v, r[f"{s}_pts"] > r[f"{o}_pts"]))
            i += 1
        R = days[d]
        if not R:
            out[d] = {}
            continue
        lg_e = 100 * tot_pts / tot_poss if tot_poss else None
        lg_t = sum(paces) / len(paces) if paces else None
        bart = {t: v[7] for t, v in R.items()}
        order = sorted(R, key=lambda t: -bart[t])
        bub = order[40:50] or order
        bo = sum(R[t][0] for t in bub) / len(bub)
        bd = sum(R[t][1] for t in bub) / len(bub)
        k = C.HCA_EFF
        prof = {}
        for t, v in R.items():
            p = {"rank": v[5], "games": v[3]}
            gs = hist.get(t)
            if gs and lg_e:
                m, th, ps = me[t], them[t], poss[t]
                p.update({
                    "efg_o": _pct(m["fgm"] + 0.5 * m["tpm"], m["fga"]), "efg_d": _pct(th["fgm"] + 0.5 * th["tpm"], th["fga"]),
                    "to_o": _pct(m["to"], ps), "to_d": _pct(th["to"], ps),
                    "orb_o": _pct(m["orb"], m["orb"] + th["drb"]), "orb_d": _pct(th["orb"], th["orb"] + m["drb"]),
                    "ftr_o": _pct(m["fta"], m["fga"]), "ftr_d": _pct(th["fta"], th["fga"]),
                    "tp_o": _pct(m["tpm"], m["tpa"]), "tp_d": _pct(th["tpm"], th["tpa"]),
                    "twp_o": _pct(m["fgm"] - m["tpm"], m["fga"] - m["tpa"]),
                    "twp_d": _pct(th["fgm"] - th["tpm"], th["fga"] - th["tpa"]),
                    "ft_o": _pct(m["ftm"], m["fta"])})
                p["sos"] = round(sum(bart[o] for o, _, _ in gs) / len(gs), 4)
                wab = 0.0
                for o, ven, won in gs:
                    kk = k * ven
                    po = R[o][2]
                    mine = bo * (1 + kk) * R[o][1] * (1 + kk) / lg_e * po / 100
                    theirs = R[o][0] * (1 - kk) * bd * (1 - kk) / lg_e * po / 100
                    wab += won - rt._phi((mine - theirs) / C.WAB_SIGMA)
                p["wab"] = round(wab, 2)
                p = {kk_: vv for kk_, vv in p.items() if vv is not None}
            prof[t] = p
        out[d] = prof
    cache.write_bytes(pickle.dumps(out))
    return out


def _key(season):
    import hashlib
    import inspect
    from lab.studies import model_daily
    prior = rt.load_prior(season)
    h = hashlib.sha1(model_daily._key(season, prior).encode())
    h.update(inspect.getsource(day_profiles).encode())
    return h.hexdigest()[:12]


def check(season=2026, day="2026-01-15"):
    """The fast profiles must match ratings.compute on the factors the rubric reads."""
    fast = day_profiles(season)[day]
    slow = rt.compute(gamelog.load(season), date.fromisoformat(day), rt.load_prior(season))
    worst = defaultdict(float)
    for t, p in slow.items():
        for k in FACTORS + ("rank",):
            if k in p or k in fast.get(t, {}):
                a, b = p.get(k), fast.get(t, {}).get(k)
                if a is None or b is None:
                    worst[k] = float("inf")
                else:
                    worst[k] = max(worst[k], abs(a - b))
    print(f"max |fast - compute| on {day}: " + ", ".join(f"{k} {v:g}" for k, v in worst.items()))


# ---------- the grid ----------

OFF_SETS = {"oliver": (40, 25, 20, 15), "shooting": (100, 0, 0, 0), "equal": (25, 25, 25, 25),
            "no_shoot": (0, 40, 30, 30)}
CAT_STEPS = (0, 1, 2, 3)


def weightings():
    """(name, cats) in the Rubric export shape. Category weights 0-3 each, four-factor sets shared by O and D."""
    seen = set()
    for wo, wd, ws, wr in itertools.product(CAT_STEPS, repeat=4):
        if not (wo or wd or ws or wr):
            continue
        g = math.gcd(math.gcd(wo, wd), math.gcd(ws, wr))
        norm = (wo // g, wd // g, ws // g, wr // g)
        for fname, f in OFF_SETS.items():
            if not (wo or wd) and fname != "oliver":
                continue
            key = (norm, fname if (wo or wd) else "")
            if key in seen:
                continue
            seen.add(key)
            cats = [
                {"weight": wo * 25, "factors": dict(zip(("efg_o", "to_o", "orb_o", "ftr_o"), f))},
                {"weight": wd * 25, "factors": dict(zip(("efg_d", "to_d", "orb_d", "ftr_d"), f))},
                {"weight": ws * 25, "factors": {"tp_o": 35, "twp_o": 35, "ft_o": 30, "tp_d": 0, "twp_d": 0}},
                {"weight": wr * 25, "factors": {"sos": 50, "wab": 50}},
            ]
            yield f"O{wo} D{wd} S{ws} R{wr} {fname if (wo or wd) else ''}".strip(), cats


PRESETS = {
    "Four factors (default)": [50, 50, 0, 0],
    "Defense first (55/45)": [45, 55, 0, 0],
    "March résumé": [40, 45, 0, 15],
}


def preset(ws):
    o, d, s, r = ws
    return [{"weight": o, "factors": {"efg_o": 40, "to_o": 25, "orb_o": 20, "ftr_o": 15}},
            {"weight": d, "factors": {"efg_d": 40, "to_d": 25, "orb_d": 20, "ftr_d": 15}},
            {"weight": s, "factors": {"tp_o": 35, "twp_o": 35, "ft_o": 30, "tp_d": 0, "twp_d": 0}},
            {"weight": r, "factors": {"sos": 50, "wab": 50}}]


# ---------- vectorised scoring ----------

def season_arrays(season):
    """Percentile array P[day, team, factor] (NaN missing), rank R[day, team], and the gradable games."""
    prof = day_profiles(season)
    days = sorted(prof)
    teams = sorted({t for p in prof.values() for t in p})
    tix = {t: i for i, t in enumerate(teams)}
    P = np.full((len(days), len(teams), len(FACTORS)), np.nan)
    Rk = np.full((len(days), len(teams)), np.nan)
    allw = [{"weight": 1, "factors": {k: 1 for k in FACTORS}}]
    for di, d in enumerate(days):
        tp = prof[d]
        for t, p in tp.items():
            Rk[di, tix[t]] = p["rank"]
        # one call to the same percentile code the Rubric page mirrors, factor by factor
        for k in FACTORS:
            pts = scores(tp, [{"weight": 1, "factors": {k: 1}}])
            for t, v in pts.items():
                if v is not None:
                    P[di, tix[t], KIX[k]] = v
    del allw
    dix = {d: i for i, d in enumerate(days)}
    games = []
    for r in gamelog.load(season):
        if r["date"] not in dix or r["close_spread"] is None:
            continue
        if r["neutral"] and r["book"] != "DraftKings":
            continue  # spots.spread_ok
        p = prof[r["date"]]
        if p.get(r["home"], {}).get("games", 0) < MIN_GAMES or p.get(r["away"], {}).get("games", 0) < MIN_GAMES:
            continue
        cover = r["h_pts"] - r["a_pts"] + r["close_spread"]
        price_h = r["close_home_price"] if r["book"] == "DraftKings" else None
        price_a = r["close_away_price"] if r["book"] == "DraftKings" else None
        games.append((dix[r["date"]], tix[r["home"]], tix[r["away"]], cover, price_h, price_a,
                      (r["open_spread"] - r["close_spread"]) if r["open_spread"] is not None else np.nan))
    G = np.array([g[:4] for g in games], dtype=float).reshape(-1, 4)
    prices = [(g[4], g[5]) for g in games]
    mv = np.array([g[6] for g in games], dtype=float)
    return P, Rk, G, prices, mv


def rubric_score(P, cats):
    """Weighted mean of factor percentiles within each category, then across categories, skipping missing."""
    num = np.zeros(P.shape[:2])
    den = np.zeros(P.shape[:2])
    for c in cats:
        if not c["weight"]:
            continue
        cn = np.zeros(P.shape[:2])
        cd = np.zeros(P.shape[:2])
        for k, w in c["factors"].items():
            if not w:
                continue
            x = P[:, :, KIX[k]]
            ok = ~np.isnan(x)
            cn += w * np.where(ok, x, 0)
            cd += w * ok
        cs = np.divide(cn, cd, out=np.full_like(cn, np.nan), where=cd > 0)
        ok = ~np.isnan(cs)
        num += c["weight"] * np.where(ok, cs, 0)
        den += c["weight"] * ok
    return np.divide(num, den, out=np.full_like(num, np.nan), where=den > 0)


def picks(arr, cats):
    """+1 back home, -1 back away, 0 no disagreement, for every gradable game."""
    P, Rk, G, _, _ = arr
    if not len(G):
        return np.zeros(0)
    S = rubric_score(P, cats)
    d, h, a = G[:, 0].astype(int), G[:, 1].astype(int), G[:, 2].astype(int)
    gap = S[d, h] - S[d, a]
    rgap = Rk[d, h] - Rk[d, a]  # positive: home ranked worse by the power rank
    dis = (gap * rgap > 0) & ~np.isnan(gap)
    return np.where(dis, np.sign(gap), 0)


def grade(arr, side, priced=False):
    """(wins, losses, pushes, units, mean open->close move toward the side) for the picked games."""
    _, _, G, prices, mv = arr
    sel = side != 0
    v = G[:, 3] * side
    w, lo = int(((v > 0) & sel).sum()), int(((v < 0) & sel).sum())
    p = int(((v == 0) & sel).sum())
    units = 0.0
    for i in np.nonzero(sel)[0]:
        if v[i] == 0:
            continue
        pr = prices[i][0] if side[i] > 0 else prices[i][1]
        pr = pr if (priced and pr) else -110.0
        units += (100 / -pr if pr < 0 else pr / 100) if v[i] > 0 else -1
    m = mv[sel & ~np.isnan(mv)] * side[sel & ~np.isnan(mv)]
    return w, lo, p, units, (float(m.mean()) if len(m) else float("nan")), len(m)


def line(label, w, lo, p, units, clv=float("nan"), nclv=0):
    n = w + lo
    if not n:
        return f"{label:<34} n=0"
    z = (w - n / 2) / math.sqrt(n / 4)
    pv = math.erfc(z / math.sqrt(2)) / 2
    c = f"  open->close {clv:+.2f} (n={nclv})" if nclv else ""
    return (f"{label:<34} {w}-{lo}-{p}  {w / n:.1%}  ROI {units / (n + p):+.1%}  p={pv:.2f}{c}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        check()
        return
    from multiprocessing import Pool
    with Pool(4) as pool:
        arrs = dict(zip(SEASONS, pool.map(season_arrays, SEASONS)))
    lined = [s for s in SEASONS if len(arrs[s][2])]
    grid = list(weightings())
    print(f"{len(grid)} weightings x {len(lined)} seasons; games graded per season: "
          + ", ".join(f"{s}:{len(arrs[s][2])}" for s in lined))

    # 1. Presets, fixed in advance (no search): every season.
    print("\nPresets (Rubric tab), back the rubric's team when it disagrees with the power rank:")
    for name, ws in PRESETS.items():
        cats = preset(ws)
        ex = np.array([grade(arrs[s], picks(arrs[s], cats)) for s in lined if s < 2024])
        ho = np.array([grade(arrs[s], picks(arrs[s], cats), True) for s in lined if s > 2024])
        print(f"  {name}")
        print("    " + line("2015-2023 consensus", *ex[:, :4].sum(0)))
        print("    " + line("2026-2027 DraftKings", *ho[:, :4].sum(0), np.nansum(ho[:, 4] * ho[:, 5]) / max(1, ho[:, 5].sum()),
                            int(ho[:, 5].sum())))

    # 2. Every weighting's per-season record (computed once, then walk-forward selection).
    rec = np.zeros((len(grid), len(lined), 4))
    for gi, (_, cats) in enumerate(grid):
        for si, s in enumerate(lined):
            w, lo, p, u, _, _ = grade(arrs[s], picks(arrs[s], cats), priced=s > 2024)
            rec[gi, si] = (w, lo, p, u)
    print("\nWalk-forward: weights chosen on earlier seasons only, then graded on the next one.")
    picked = {}
    tot = np.zeros(4)
    hold = np.zeros(4)
    for si, s in enumerate(lined):
        if si < 2:
            continue
        tr = rec[:, :si, :2].sum(1)
        n = tr.sum(1)
        rate = np.where(n >= MIN_TRAIN, tr[:, 0] / np.maximum(n, 1), -1)
        gi = int(rate.argmax())
        picked[s] = grid[gi][0]
        r = rec[gi, si]
        (hold if s > 2024 else tot).__iadd__(r)
        print(f"  {s}: chose {grid[gi][0]:<22} (train {rate[gi]:.1%}, n={int(n[gi])})  -> "
              + line("", *r).strip())
    print("  " + line("explore total 2017-2023", *tot))
    print("  " + line("holdout total 2026-2027 (DK price)", *hold))

    # The weighting the procedure carries into the holdout, season by season (descriptive).
    final = dict(grid)[picked[lined[-1]]]
    print(f"\n{picked[lined[-1]]}, every season (open->close = DraftKings line move toward the pick):")
    for s in lined:
        w, lo, p, u, clv, nclv = grade(arrs[s], picks(arrs[s], final), priced=s > 2024)
        print("  " + line(str(s), w, lo, p, u, clv, nclv))
    for label, f in (("first 40 game days", lambda d: d < 40), ("day 40 on", lambda d: d >= 40)):
        for era, ss in (("2015-2023", [x for x in lined if x < 2024]), ("2026-2027", [x for x in lined if x > 2024])):
            r = np.array([grade(arrs[x], np.where(f(arrs[x][2][:, 0]), picks(arrs[x], final), 0), x > 2024)[:4]
                          for x in ss]).sum(0)
            print("  " + line(f"{era}, {label}", *r))

    # 3. How lucky is the best in-sample weighting? Spread of explore records across the grid.
    allex = rec[:, [i for i, s in enumerate(lined) if s < 2024], :2].sum(1)
    rates = allex[:, 0] / allex.sum(1)
    print(f"\nAcross all {len(grid)} weightings, 2015-2023 cover rate: min {rates.min():.1%}, "
          f"median {np.median(rates):.1%}, max {rates.max():.1%} (n per weighting {int(allex.sum(1).min())}-"
          f"{int(allex.sum(1).max())})")
    top = np.argsort(-rates)[:10]
    hi = [i for i, s in enumerate(lined) if s > 2024]
    print("Top 10 on 2015-2023, and the same weighting on 2026-27 (DK price):")
    for gi in top:
        h = rec[gi, hi].sum(0)
        print(f"  {grid[gi][0]:<24} explore {rates[gi]:.1%} (n={int(allex[gi].sum())})  holdout "
              + line("", *h).strip())
    hall = rec[:, hi, :2].sum(1)
    hr = hall[:, 0] / hall.sum(1)
    print(f"Rank correlation, explore vs holdout cover rate across the grid: "
          f"{np.corrcoef(np.argsort(np.argsort(rates)), np.argsort(np.argsort(hr)))[0, 1]:+.2f}")


if __name__ == "__main__":
    main()
