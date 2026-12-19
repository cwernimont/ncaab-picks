"""Neutral-site totals on the edge projection (lab/findings/2026-12-19-neutral-totals.md).

The March study found that on the old efficiency projection, totals at neutral sites ran
below the model relative to campus games (-1.10 vs +2.07 in March, -0.59 vs +1.32 in November)
and NIT/CBI/CIT totals ran 6 points above it. This re-measures that on `quant/model/edge.py`,
walk-forward, and tests fixes:

  residual  actual minus edge total by month and site, and by event type
  variants  edge + a neutral-site total term (additive, or a factor on the pace total), with
            and without a minor-postseason term; each refit walk-forward. "edge" is the spec
            before this study; "late+postL" is the one adopted (neutral in March-April plus
            the live minor-postseason flag)
  calib     the live slate calibration (one total scale per day) vs separate scales for
            neutral and campus games

Walk-forward as in lab/studies/model_edge.py: each test season is predicted by a model fit on
earlier seasons' results only. Explore = test seasons 2017-2023, graded against the consensus
close (totals have no neutral-site sign problem, so neutral games stay in); holdout = 2026-27,
DraftKings open and close.

Events come from ESPN scoreboard notes (lab/studies/march_data.py, Feb 24 - Apr 10, cached in
lab/out/march): conference tournaments, NCAA (incl. First Four), and NIT/CBI/CIT and the other
minor postseason events. Neutral games in November-December are the holiday tournaments.

    python -m lab.studies.neutral_totals [residual variants calib]
"""
import hashlib
import inspect
import math
import pickle
import sys
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from lab.studies import march_data, model_edge as me
from lab.studies.model_review import MARKETS
from quant import config as C
from quant.model import edge

OUT = Path(__file__).resolve().parent.parent / "out" / "neutral_totals"
TAG_SEASONS = (2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026)
EVENTS = ("campus", "conf_campus", "holiday", "neutral_other", "conf", "ncaa", "minor_post")
EVENT_NAME = {"campus": "regular season, campus", "conf_campus": "conf tourney, campus",
              "holiday": "Nov-Dec neutral (holiday events)", "neutral_other": "other neutral (Jan-Feb)",
              "conf": "conf tourney, neutral", "ncaa": "NCAA incl. First Four",
              "minor_post": "NIT/CBI/CIT and other minor postseason"}


def event(g: dict, tags: dict) -> str:
    t = tags.get(g["game_id"])
    if t:
        if t["kind"] == "conf":
            return "conf" if g["neutral"] else "conf_campus"
        if t["kind"] in ("ncaa", "first_four"):
            return "ncaa"
        if t["kind"] == "post_other":
            return "minor_post"
    if g["neutral"]:
        return "holiday" if g["date"][5:7] in ("11", "12") else "neutral_other"
    return "campus"


def frame() -> list[dict]:
    rows = me.frame()
    tags = {}
    for s in TAG_SEASONS:
        tags.update(march_data.tags(s))
    for g in rows:
        g["event"] = event(g, tags)
        g["minor_post"] = g["event"] == "minor_post"
        g["month"] = int(g["date"][5:7])
        # Totals carry no side, so the consensus close counts at neutral sites too.
        g["close_tn"] = g["close_total"] if g["book"] in MARKETS else None
    return rows


# --- walk-forward fit: the edge spec plus optional extra total columns -------------------------

VARIANTS = {
    "edge": lambda g, ft: [],
    "neutral": lambda g, ft: [1.0 if g["neutral"] else 0.0],
    "neutral_x": lambda g, ft: [ft[1] if g["neutral"] else 0.0],      # a factor on the pace total
    "post": lambda g, ft: [1.0 if g["minor_post"] else 0.0],
    "neutral+post": lambda g, ft: [1.0 if g["neutral"] else 0.0, 1.0 if g["minor_post"] else 0.0],
    "events": lambda g, ft: [1.0 if g["event"] == e else 0.0
                             for e in ("holiday", "neutral_other", "conf", "ncaa", "minor_post")],
    # Live-able forms (added after the first run; see the findings file on what that costs the holdout).
    "neutral+postL": lambda g, ft: [1.0 if g["neutral"] else 0.0, 1.0 if g["post_live"] else 0.0],
    "split": lambda g, ft: [1.0 if g["neutral"] and not g["late"] else 0.0, 1.0 if g["neutral"] and g["late"] else 0.0],
    "split+postL": lambda g, ft: [1.0 if g["neutral"] and not g["late"] else 0.0,
                                  1.0 if g["neutral"] and g["late"] else 0.0, 1.0 if g["post_live"] else 0.0],
    "late+postL": lambda g, ft: [1.0 if g["neutral"] and g["late"] else 0.0, 1.0 if g["post_live"] else 0.0],
}

ROWS: list[dict] = []
N_NEW = 2


def _fold(s: int):
    train = [g for g in ROWS if g["season"] < s]
    test = [g for g in ROWS if g["season"] == s]
    # Settings shared by every variant, fit exactly as model_edge.fit_predict fits the edge spec.
    y_m = np.array([g["margin"] for g in train], float)
    y_t = np.array([g["total"] for g in train], float)
    best = None
    for ad in (0.0, 0.25, 0.5, 0.75, 1.0):
        for ao in (0.0, 0.25, 0.5, 0.75, 1.0):
            p = np.array([me.proj_luck(g, ad, ao) for g in train])
            err = np.mean(np.abs(p[:, 0] - y_m)) + np.mean(np.abs(p[:, 1] - y_t))
            if best is None or err < best[0]:
                best = (err, ad, ao)
    ad, ao = best[1], best[2]
    lh = np.log(np.array([g["h_t"] / g["lg_tempo"] for g in train]))
    la = np.log(np.array([g["a_t"] / g["lg_tempo"] for g in train]))
    X = np.column_stack([np.ones(len(train)), lh, la, lh * la, np.abs(lh - la)])
    ok = np.array([g["act_poss"] is not None for g in train])
    lp = np.log(np.array([(g["act_poss"] or 1) / g["lg_tempo"] for g in train]))
    beta_p = me.ols(X[ok], lp[ok])
    res = defaultdict(list)
    for g in train:
        if g["conf_game"] and g["h_conf"] == g["a_conf"]:
            res[g["h_conf"]].append(g["total"] - me.base(g)[1])
    conf_adj = {k: sum(v) / (len(v) + 300) for k, v in res.items()}
    params = {"luck": (ad, ao), "pace": tuple(float(x) for x in beta_p), "conf": conf_adj,
              "margin": (), "total": ()}
    # The study's "edge" is the spec before this study: drop the two columns it added
    # (neutral in March-April, minor postseason), which "late+postL" puts back.
    Ftr = [(f[0], f[1][:-N_NEW]) for f in (me.edge_features(g, params) for g in train)]
    Fte = [(f[0], f[1][:-N_NEW]) for f in (me.edge_features(g, params) for g in test)]
    params["margin"] = tuple(float(x) for x in me.ols(np.array([f[0] for f in Ftr]), y_m, ridge=10.0))
    pm = np.array([f[0] for f in Fte]) @ np.array(params["margin"])
    out = {"margin": pm, "params": params, "beta": {}}
    for name, extra in VARIANTS.items():
        Ttr = np.array([f[1] + extra(g, f[1]) for g, f in zip(train, Ftr)])
        Tte = np.array([f[1] + extra(g, f[1]) for g, f in zip(test, Fte)])
        beta = me.ols(Ttr, y_t, ridge=10.0)
        out[name] = Tte @ beta
        out["beta"][name] = beta
    # Parity: the production spec (quant/model/edge.py) through its own code path.
    params["total"] = tuple(out["beta"]["late+postL"])
    prod = np.array([me.edge_project(g, params)[1] for g in test])
    out["parity"] = float(np.max(np.abs(prod - out["late+postL"]))) if len(test) else 0.0
    return s, out


def walk_forward(rows: list[dict]) -> dict[int, dict]:
    global ROWS
    OUT.mkdir(parents=True, exist_ok=True)
    key = (hashlib.sha1((inspect.getsource(_fold) + inspect.getsource(edge)).encode()).hexdigest(),
           len(rows), sum(g["total"] for g in rows), tuple(VARIANTS), tuple(sorted(
        (e, sum(g["event"] == e for g in rows)) for e in EVENTS)))
    cache = OUT / "wf.pkl"
    if cache.exists():
        k, wf = pickle.loads(cache.read_bytes())
        if k == key:
            return wf
    ROWS = rows
    seasons = list(me.TEST_EXPLORE) + list(me.TEST_HOLDOUT)
    with Pool(min(len(seasons), 9)) as pool:
        wf = dict(pool.map(_fold, seasons))
    cache.write_bytes(pickle.dumps((key, wf)))
    return wf


# --- grading ---------------------------------------------------------------------------------

def mean_ci(x) -> str:
    x = np.asarray(x, float)
    if len(x) < 2:
        return f"{'n/a':>14}"
    return f"{x.mean():+.2f} ±{1.96 * x.std(ddof=1) / math.sqrt(len(x)):.2f}"


def attach(rows, wf, name="edge"):
    by = defaultdict(list)
    for g in rows:
        by[g["season"]].append(g)
    for s in wf:
        for g, t in zip(by[s], wf[s][name]):
            g[f"t_{name}"] = float(t)


def part(g) -> str:
    return "holdout" if g["season"] in me.TEST_HOLDOUT else "explore" if g["season"] in me.TEST_EXPLORE else ""


def section_residual(rows, wf):
    attach(rows, wf, "edge")
    test = [g for g in rows if part(g)]
    print("\n== Actual minus edge total (walk-forward), by month and site; and close minus edge ==")
    print("   (line = consensus close for explore, DraftKings close for holdout; all sites)")
    for p in ("explore", "holdout"):
        print(f"  [{p}]")
        print(f"  {'month':<6} {'campus':>22} {'neutral':>22}   {'gap':>6}   close-model c / n     actual-close c / n")
        for mo in (11, 12, 1, 2, 3, 4):
            gs = [g for g in test if part(g) == p and g["month"] == mo]
            if not gs:
                continue
            c = [g["total"] - g["t_edge"] for g in gs if not g["neutral"]]
            n = [g["total"] - g["t_edge"] for g in gs if g["neutral"]]
            cl = lambda nn: [g["close_tn"] - g["t_edge"] for g in gs if g["neutral"] == nn and g["close_tn"]]
            ac = lambda nn: [g["total"] - g["close_tn"] for g in gs if g["neutral"] == nn and g["close_tn"]]
            gap = (np.mean(n) - np.mean(c)) if n and c else float("nan")
            print(f"  {mo:<6} {mean_ci(c):>14} ({len(c):>5}) {mean_ci(n):>14} ({len(n):>5})   {gap:+6.2f}   "
                  f"{np.mean(cl(False)) if cl(False) else 0:+.2f} / {np.mean(cl(True)) if cl(True) else 0:+.2f}"
                  f"        {np.mean(ac(False)) if ac(False) else 0:+.2f} / {np.mean(ac(True)) if ac(True) else 0:+.2f}")
    print("\n== By event type: actual - edge, close - edge, actual - close; pace actual / projected ==")
    for p in ("explore", "holdout"):
        print(f"  [{p}]")
        for e in EVENTS:
            gs = [g for g in test if part(g) == p and g["event"] == e]
            if not gs:
                continue
            gl = [g for g in gs if g["close_tn"]]
            pace = [g["act_poss"] / (g["h_t"] * g["a_t"] / g["lg_tempo"]) for g in gs if g["act_poss"]]
            print(f"  {EVENT_NAME[e]:<40} n={len(gs):<6} actual-edge {mean_ci([g['total'] - g['t_edge'] for g in gs])}"
                  f"   close-edge {mean_ci([g['close_tn'] - g['t_edge'] for g in gl])} (n={len(gl)})"
                  f"   actual-close {mean_ci([g['total'] - g['close_tn'] for g in gl])}"
                  f"   pace {np.mean(pace):.3f}")
    # March only, the original finding's frame.
    print("  March only, campus vs neutral (all events):")
    for p in ("explore", "holdout"):
        gs = [g for g in test if part(g) == p and g["month"] == 3]
        for nn in (False, True):
            x = [g["total"] - g["t_edge"] for g in gs if g["neutral"] == nn]
            print(f"    {p:<8} {'neutral' if nn else 'campus ':<8} {mean_ci(x)} (n={len(x)})")


def section_confidence(rows, wf):
    """Is the minor postseason harder to project? Residual SDs, and the model's total side
    against the close (|gap| >= 4) by event, before and after the new terms."""
    attach(rows, wf, "edge")
    attach(rows, wf, "late+postL")
    by = defaultdict(list)
    for g in rows:
        by[g["season"]].append(g)
    for s in wf:
        for g, m in zip(by[s], wf[s]["margin"]):
            g["m_edge"] = float(m)
    print("\n== By event: residual SD (margin, total), and the model total side vs the close at |gap| >= 4 ==")
    for p in ("explore", "holdout"):
        print(f"  [{p}]")
        for e in EVENTS:
            gs = [g for g in rows if part(g) == p and g["event"] == e]
            if len(gs) < 20:
                continue
            sdm = np.std([g["margin"] - g["m_edge"] for g in gs])
            sdt = np.std([g["total"] - g["t_edge"] for g in gs])
            cells = []
            for name in ("edge", "late+postL"):
                w = n = 0
                for g in gs:
                    if g["close_tn"] is None:
                        continue
                    x, y = g[f"t_{name}"] - g["close_tn"], g["total"] - g["close_tn"]
                    if abs(x) < 4 or y == 0:
                        continue
                    n += 1
                    w += (x > 0) == (y > 0)
                cells.append(f"{name} {w}-{n - w} {w / max(n, 1):.1%}")
            print(f"  {EVENT_NAME[e]:<40} n={len(gs):<6} SD margin {sdm:5.2f}  total {sdt:5.2f}   " + "   ".join(cells))


def slope(pairs):
    if len(pairs) < 30:
        return f"{'n/a':>14}"
    b, se = me.slope([p[0] for p in pairs], [p[1] for p in pairs])
    return f"{b:+.3f} ±{1.96 * se:.3f}"


def grade(gs, pt, label):
    """Total MAE and gap share vs the open and close, all games and neutral games."""
    y = np.array([g["total"] for g in gs])
    mae = np.mean(np.abs(pt - y))
    neu = np.array([g["neutral"] for g in gs])
    mae_n = np.mean(np.abs(pt[neu] - y[neu]))
    cells = []
    for which, key in (("close", "close_tn"), ("open", "open_t")):
        for sub in ("all", "neutral"):
            pairs = [(t - g[key], g["total"] - g[key]) for g, t in zip(gs, pt)
                     if g[key] is not None and (sub == "all" or g["neutral"])]
            cells.append(f"{which}/{sub} {slope(pairs)} (n={len(pairs)})")
    return f"  {label:<14} MAE {mae:.3f}  neutral MAE {mae_n:.3f}  " + "  ".join(cells)


def section_variants(rows, wf):
    print("\n== Walk-forward variants: total MAE and gap share (slope of actual-line on model-line, 95% CI) ==")
    by = defaultdict(list)
    for g in rows:
        by[g["season"]].append(g)
    for p, seasons in (("explore", me.TEST_EXPLORE), ("holdout", me.TEST_HOLDOUT)):
        print(f"  [{p}]")
        gs = [g for s in seasons for g in by[s]]
        for name in VARIANTS:
            pt = np.concatenate([wf[s][name] for s in seasons])
            print(grade(gs, pt, name))
    print("  coefficients on the extra columns, fold by fold:")
    for s in sorted(wf):
        cells = []
        for name in VARIANTS:
            k = len(VARIANTS[name]({"neutral": 0, "minor_post": 0, "event": "", "late": 0, "post_live": 0}, [0, 0]))
            if k:
                cells.append(f"{name} {np.round(wf[s]['beta'][name][-k:], 2).tolist()}")
        print(f"    {s}: " + "  ".join(cells))
    # Per season MAE, edge vs neutral variants.
    show = ("edge", "neutral", "neutral+postL", "split", "split+postL", "late+postL")
    print("  per test season, total MAE  " + " / ".join(show) + ":")
    for s in sorted(wf):
        y = np.array([g["total"] for g in by[s]])
        print(f"    {s}: " + " / ".join(f"{np.mean(np.abs(wf[s][n] - y)):.3f}" for n in show))
    print("  per test season, actual minus edge: holiday / conf neutral / NCAA / minor post / campus")
    attach(rows, wf, "edge")
    for s in sorted(wf):
        cells = []
        for e in ("holiday", "conf", "ncaa", "minor_post", "campus"):
            x = [g["total"] - g["t_edge"] for g in by[s] if g["event"] == e]
            cells.append(f"{np.mean(x):+.2f} ({len(x)})" if x else "   -   ")
        print(f"    {s}: " + "  ".join(cells))
    print("  residual by event, actual minus variant (explore | holdout):")
    for name in show:
        attach(rows, wf, name)
        cells = []
        for e in ("campus", "holiday", "conf", "ncaa", "minor_post"):
            ex = [g["total"] - g[f"t_{name}"] for g in rows if part(g) == "explore" and g["event"] == e]
            ho = [g["total"] - g[f"t_{name}"] for g in rows if part(g) == "holdout" and g["event"] == e]
            cells.append(f"{e} {np.mean(ex) if ex else 0:+.2f} | {np.mean(ho) if ho else 0:+.2f}")
        print(f"    {name:<13} " + "  ".join(cells))


def section_calib(rows, wf, name="edge"):
    """Slate calibration as annotate does it (least squares through the origin, clamped, at least
    CALIBRATE_MIN_GAMES games), fit to the line being graded, pooled vs split by site."""
    attach(rows, wf, name)
    lo, hi = C.CALIBRATE_BOUNDS["total"]
    print(f"\n== Slate calibration of {name} totals: pooled scale vs neutral/campus scales ==")
    for which, key in (("close", "close_tn"), ("open", "open_t")):
        for p in ("explore", "holdout"):
            gs = [g for g in rows if part(g) == p]
            if which == "open" and p == "explore":
                continue
            by_day = defaultdict(list)
            for g in gs:
                by_day[g["date"]].append(g)

            def k(pairs):
                if len(pairs) < C.CALIBRATE_MIN_GAMES:
                    return None
                den = sum(m * m for m, _ in pairs)
                return min(max(sum(m * x for m, x in pairs) / den, lo), hi)
            out = {"raw": [], "pooled": [], "split": []}
            for d, day in by_day.items():
                lined = [g for g in day if g[key] is not None]
                kp = k([(g[f"t_{name}"], g[key]) for g in lined]) or 1.0
                kn = k([(g[f"t_{name}"], g[key]) for g in lined if g["neutral"]])
                kc = k([(g[f"t_{name}"], g[key]) for g in lined if not g["neutral"]])
                for g in day:
                    t = g[f"t_{name}"]
                    ks = (kn if g["neutral"] else kc) or kp
                    for lab, v in (("raw", t), ("pooled", kp * t), ("split", ks * t)):
                        out[lab].append((g, v))
            for lab, pr in out.items():
                gg = [g for g, _ in pr]
                print(grade(gg, np.array([v for _, v in pr]), f"{p} @{which} {lab}"))


def main():
    want = sys.argv[1:] or ["residual", "variants", "calib"]
    rows = frame()
    print(f"{len(rows)} games; events: " + ", ".join(f"{e} {sum(g['event'] == e for g in rows)}" for e in EVENTS))
    wf = walk_forward(rows)
    if "residual" in want:
        section_residual(rows, wf)
        section_confidence(rows, wf)
    if "variants" in want:
        section_variants(rows, wf)
        print("  parity, late+postL vs quant.model.edge.project, largest difference by fold: "
              + ", ".join(f"{s} {wf[s]['parity']:.1e}" for s in sorted(wf)))
    if "calib" in want:
        section_calib(rows, wf)
        section_calib(rows, wf, "late+postL")


if __name__ == "__main__":
    main()
