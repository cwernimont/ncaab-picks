"""Model review: how good is the projection, what should its settings be, and how much
of a model-vs-market gap is real? Every number is out of sample in time (ratings are the
morning-of ratings from lab.studies.model_daily).

    python -m lab.studies.model_review                 # all sections, current settings
    python -m lab.studies.model_review accuracy hca    # just some sections

Explore = seasons 2016-2025, holdout = 2026-2027 (the seasons with open+close lines).
Sections:
  books     who made the logged line (DraftKings / consensus / other models) and how it behaves
  accuracy  per-season MAE of the raw model and the closing line, biases, compression slopes
  hca       home-court size: the home edge left in results and in the market at each HCA_EFF
  scale     is the spread/total compression structural? fixed scales vs slate calibration
  weight    share of the model-vs-close gap that is real (the honest MODEL_WEIGHT), by segment
  open      does the model's gap against the OPENING line predict where the line closes?
"""
import math
import sys
from collections import defaultdict

import numpy as np

from lab import lines
from lab.studies import model_daily
from quant import config as C

EXPLORE = range(2016, 2026)  # 2015 has no prior (no 2014 data)
HOLDOUT = (2026, 2027)
SEASONS = range(2016, 2028)
MIN_DAY = 14  # skip each season's first two weeks (no prior before 2027 for most seasons)


def proj(g: dict, hca: float | None = None) -> tuple[float, float]:
    """quant.model.project on a model_daily row: (margin, total)."""
    k = 0.0 if g["neutral"] else (C.HCA_EFF if hca is None else hca)
    poss = g["h_t"] * g["a_t"] / g["lg_tempo"]
    hp = g["h_o"] * (1 + k) * g["a_d"] * (1 + k) / g["lg_eff"] * poss / 100
    ap = g["a_o"] * (1 - k) * g["h_d"] * (1 - k) / g["lg_eff"] * poss / 100
    return hp - ap, hp + ap


MARKETS = ("DraftKings", "consensus")  # numberfire / teamrankings rows are models, not markets


def add_proj(rows: list[dict], hca: float | None = None) -> None:
    for g in rows:
        g["pm"], g["pt"] = proj(g, hca)
        # closes the game log flags are out (lab/lines.py): ESPN's consensus lines for neutral-site
        # games were often pinned to the wrong team (model says home by 8+, "line" makes home the dog)
        market = g["book"] in MARKETS and lines.close_ok(g)
        g["mkt_m"] = -g["close_spread"] if g["close_spread"] is not None and market else None
        g["mkt_t"] = g["close_total"] if market else None


def ols(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Coefficients and standard errors."""
    beta, *_ = np.linalg.lstsq(x, y, rcond=None)
    resid = y - x @ beta
    dof = max(len(y) - x.shape[1], 1)
    cov = (resid @ resid / dof) * np.linalg.pinv(x.T @ x)
    return beta, np.sqrt(np.diag(cov))


def blend(rows: list[dict], market: str) -> tuple[float, float, int]:
    """Through-origin slope of (actual - close) on (model - close): the share of a gap that's real."""
    if market == "spread":
        s = [(g["pm"] - g["mkt_m"], g["margin"] - g["mkt_m"]) for g in rows if g["mkt_m"] is not None]
    else:
        s = [(g["pt"] - g["mkt_t"], g["total"] - g["mkt_t"]) for g in rows if g["mkt_t"] is not None]
    if len(s) < 30:
        return float("nan"), float("nan"), len(s)
    a = np.array(s)
    b, se = ols(a[:, :1], a[:, 1])
    return b[0], se[0], len(s)


def load(hca: float | None = None) -> list[dict]:
    rows = model_daily.games(SEASONS, min_day=MIN_DAY)
    add_proj(rows, hca)
    return rows


def by_season(rows):
    out = defaultdict(list)
    for g in rows:
        out[g["season"]].append(g)
    return dict(sorted(out.items()))


def section_accuracy(rows):
    print("\n== Accuracy by season (raw model, no calibration; games from day 14) ==")
    print(f"  {'season':<7}{'games':>6} {'mMAE':>6} {'closeMAE':>8} {'tMAE':>6} {'closeT':>7}"
          f" {'homeBias':>8} {'totBias':>7} {'slopeM':>6} {'mktSlope':>8} {'slopeT':>6}")
    for s, gs in by_season(rows).items():
        m = np.array([(g["pm"], g["margin"]) for g in gs])
        t = np.array([(g["pt"], g["total"]) for g in gs])
        lined = [g for g in gs if g["mkt_m"] is not None]
        tl = [g for g in gs if g["mkt_t"] is not None]
        cm = np.mean([abs(g["mkt_m"] - g["margin"]) for g in lined]) if lined else float("nan")
        ct = np.mean([abs(g["mkt_t"] - g["total"]) for g in tl]) if len(tl) > 100 else float("nan")
        hb = np.mean([g["pm"] - g["margin"] for g in gs if not g["neutral"]])
        tb = np.mean(t[:, 0] - t[:, 1])
        slope_m = (m[:, 0] @ m[:, 1]) / (m[:, 0] @ m[:, 0])
        slope_t = np.polyfit(t[:, 0], t[:, 1], 1)[0]
        mk = np.array([(g["pm"], g["mkt_m"]) for g in lined]) if lined else None
        mkt_slope = (mk[:, 0] @ mk[:, 1]) / (mk[:, 0] @ mk[:, 0]) if lined else float("nan")
        print(f"  {s:<7}{len(gs):>6} {np.mean(abs(m[:, 0] - m[:, 1])):>6.2f} {cm:>8.2f} "
              f"{np.mean(abs(t[:, 0] - t[:, 1])):>6.2f} {ct:>7.2f} {hb:>+8.2f} {tb:>+7.2f} "
              f"{slope_m:>6.3f} {mkt_slope:>8.3f} {slope_t:>6.3f}")
    print("  homeBias: mean(model margin - actual), home games only. totBias: model total - actual.")
    print("  slopeM: actual margin ~ k * model (k>1: model compressed). mktSlope: close ~ k * model.")
    print("  slopeT: actual total ~ a + k * model total (k<1: model totals too spread out).")


def section_hca(rows):
    print("\n== Home court: points of home edge the model misses (home games, day 14+) ==")
    print("  residual = actual (or close) home margin - model margin at that HCA_EFF")
    for hca in (0.010, 0.012, 0.014, 0.016):
        add_proj(rows, hca)
        for label, seasons in (("explore", EXPLORE), ("holdout", HOLDOUT)):
            gs = [g for g in rows if not g["neutral"] and g["season"] in seasons]
            ra = np.array([g["margin"] - g["pm"] for g in gs])
            rm = np.array([g["mkt_m"] - g["pm"] for g in gs if g["mkt_m"] is not None])
            mae = np.mean([abs(g["pm"] - g["margin"]) for g in gs])
            print(f"  HCA {hca:.3f} {label:<8} n={len(gs):<6} vs actual {ra.mean():+.2f} ±{1.96 * ra.std() / math.sqrt(len(ra)):.2f}"
                  f"   vs close {rm.mean():+.2f} ±{1.96 * rm.std() / math.sqrt(len(rm)):.2f} (n={len(rm)})   margin MAE {mae:.3f}")
    add_proj(rows)
    print("  (ratings here were built at the current HCA_EFF; see --hca-grid for a full rebuild)")


def section_scale(rows):
    print("\n== Compression: fixed scales fit on explore vs slate calibration ==")
    ex = [g for g in rows if g["season"] in EXPLORE]
    m = np.array([(g["pm"], g["margin"]) for g in ex])
    k_m = (m[:, 0] @ m[:, 1]) / (m[:, 0] @ m[:, 0])
    t = np.array([(g["pt"], g["total"]) for g in ex])
    k_t = (t[:, 0] @ t[:, 1]) / (t[:, 0] @ t[:, 0])
    a_t, b_t = np.polyfit(t[:, 0], t[:, 1], 1)[::-1]
    print(f"  explore fit: actual margin = {k_m:.4f} x model;  actual total = {k_t:.4f} x model"
          f"  (or {a_t:+.1f} + {b_t:.3f} x model)")
    # Slate calibration as production does it: per day, scale to the market's lines.
    for label, seasons in (("explore", EXPLORE), ("holdout", HOLDOUT)):
        gs = [g for g in rows if g["season"] in seasons and g["mkt_m"] is not None]
        days = defaultdict(list)
        for g in gs:
            days[g["date"]].append(g)
        err = defaultdict(list)
        for d, dg in days.items():
            sp = [(g["pm"], g["mkt_m"]) for g in dg]
            tp = [(g["pt"], g["mkt_t"]) for g in dg if g["mkt_t"] is not None]
            from quant.model.core import calibrate
            cal = calibrate(sp, tp)
            for g in dg:
                err["raw_m"].append(abs(g["pm"] - g["margin"]))
                err["slate_m"].append(abs(g["pm"] * cal["spread_scale"] - g["margin"]))
                err["fixed_m"].append(abs(g["pm"] * k_m - g["margin"]))
                err["close_m"].append(abs(g["mkt_m"] - g["margin"]))
                if g["mkt_t"] is not None:
                    err["raw_t"].append(abs(g["pt"] - g["total"]))
                    err["slate_t"].append(abs(g["pt"] * cal["total_scale"] - g["total"]))
                    err["fixed_t"].append(abs(g["pt"] * k_t - g["total"]))
                    err["lin_t"].append(abs(a_t + b_t * g["pt"] - g["total"]))
                    err["close_t"].append(abs(g["mkt_t"] - g["total"]))
        print(f"  {label:<8} margin MAE: raw {np.mean(err['raw_m']):.3f}  slate {np.mean(err['slate_m']):.3f}"
              f"  fixed {np.mean(err['fixed_m']):.3f}  close {np.mean(err['close_m']):.3f}  (n={len(err['raw_m'])})")
        if err["raw_t"]:
            print(f"  {label:<8} total  MAE: raw {np.mean(err['raw_t']):.3f}  slate {np.mean(err['slate_t']):.3f}"
                  f"  fixed {np.mean(err['fixed_t']):.3f}  linear {np.mean(err['lin_t']):.3f}"
                  f"  close {np.mean(err['close_t']):.3f}  (n={len(err['raw_t'])})")


def segments(g):
    sd = g["season_day"]
    yield "all"
    yield "early (<45d)" if sd < 45 else "mid (45-90d)" if sd < 90 else "late (90d+)"
    yield "conf" if g["conf_game"] else "non-conf"
    yield "neutral" if g["neutral"] else "home/away"
    sp = abs(g["close_spread"]) if g["close_spread"] is not None else 0
    yield "|spread|<5" if sp < 5 else "|spread| 5-12" if sp < 12 else "|spread| 12+"


def section_books(rows):
    print("\n== Who made the 'line'? Blend slope and MAE by source (all seasons, day 14+) ==")
    for book in sorted({g["book"] for g in rows if g["close_spread"] is not None}):
        gs = [dict(g, mkt_m=-g["close_spread"], mkt_t=g["close_total"]) for g in rows
              if g["book"] == book and g["close_spread"] is not None]
        b, se, n = blend(gs, "spread")
        mae = np.mean([abs(g["mkt_m"] - g["margin"]) for g in gs])
        mm = np.mean([abs(g["pm"] - g["margin"]) for g in gs])
        print(f"  {book:<12} n={n:<6} line misses by {mae:.2f}, model by {mm:.2f}; share of gap real {b:+.3f} ±{se:.3f}")


def section_weight(rows, scale_m: float = 1.0, scale_t: float = 1.0):
    print(f"\n== Share of the model-vs-close gap that is real (slope; MODEL_WEIGHT should be ~this) ==")
    print(f"  model margin x{scale_m:.3f}, total x{scale_t:.3f}; slope ± 1 s.e.")
    saved = [(g["pm"], g["pt"]) for g in rows]
    for g in rows:
        g["pm"], g["pt"] = g["pm"] * scale_m, g["pt"] * scale_t
    for market in ("spread", "total"):
        seg = defaultdict(lambda: {"explore": [], "holdout": []})
        for g in rows:
            part = "holdout" if g["season"] in HOLDOUT else "explore"
            for s in segments(g):
                seg[s][part].append(g)
        for s, parts in seg.items():
            cells = []
            for part in ("explore", "holdout"):
                b, se, n = blend(parts[part], market)
                cells.append(f"{part} {b:+.3f} ±{se:.3f} (n={n})")
            print(f"  {market:<6} {s:<15} " + "   ".join(cells))
    for g, (pm, pt) in zip(rows, saved):
        g["pm"], g["pt"] = pm, pt


def section_open(rows):
    print("\n== Does the model's gap vs the OPEN predict the move to the close? ==")
    print("  slope of (close - open) on (model - open), market-implied margin/total; holdout only has opens")
    for market, mk, ok in (("spread", "close_spread", "open_spread"), ("total", "close_total", "open_total")):
        for season in SEASONS:
            gs = [g for g in rows if g["season"] == season and g[ok] is not None and g[mk] is not None]
            if len(gs) < 100:
                continue
            if market == "spread":
                x = np.array([g["pm"] + g[ok] for g in gs])   # model margin - open implied margin
                y = np.array([-(g[mk] - g[ok]) for g in gs])   # move toward home, in margin terms
                res = np.array([g["margin"] + g[ok] for g in gs])  # actual vs open
            else:
                x = np.array([g["pt"] - g[ok] for g in gs])
                y = np.array([g[mk] - g[ok] for g in gs])
                res = np.array([g["total"] - g[ok] for g in gs])
            b, se = ols(x[:, None], y)
            b2, se2 = ols(x[:, None], res)
            agree = np.mean(np.sign(x[y != 0]) == np.sign(y[y != 0]))
            print(f"  {market:<6} {season}  n={len(gs):<5} move = {b[0]:.3f}±{se[0]:.3f} x gap;"
                  f"  line moved model's way {agree:.1%} of moves;  result-vs-open slope {b2[0]:.3f}±{se2[0]:.3f}")
            cells = []
            for lo, hi in ((0, 2), (2, 4), (4, 6), (6, 99)):
                m = (abs(x) >= lo) & (abs(x) < hi) & (res != 0)
                if m.sum() >= 20:
                    w = np.mean(np.sign(x[m]) == np.sign(res[m]))
                    cells.append(f"{lo}-{hi if hi < 99 else '+'}: {w:.1%} n={m.sum()}")
            print(f"         model side at the OPEN number wins: " + "   ".join(cells))


SECTIONS = {"books": section_books, "accuracy": section_accuracy, "hca": section_hca, "scale": section_scale,
            "weight": section_weight, "open": section_open}


def main() -> None:
    want = sys.argv[1:] or list(SECTIONS)
    rows = load()
    print(f"{len(rows)} games with morning ratings, seasons {min(g['season'] for g in rows)}-"
          f"{max(g['season'] for g in rows)}, HCA_EFF {C.HCA_EFF}, RECENCY {C.RECENCY}, "
          f"PRIOR_GAMES {C.PRIOR_GAMES}")
    for s in want:
        SECTIONS[s](rows)


if __name__ == "__main__":
    main()
