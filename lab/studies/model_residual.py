"""Market-residual model: predict what the closing line gets wrong.

Targets (from the home side / the over):
  cover = actual margin + close spread    (>0: home beat the close)
  over  = actual total  - close total     (>0: over)
Inputs: the model-vs-close gap (our morning projection minus the market's number), its
odd transforms and interactions (gap^2, gap x early season, gap x neutral, gap x |spread|,
...), and every point-in-time feature in lab.features (four factors, rest, streaks, ATS
form, luck, line moves, calendar).

Fit on EXPLORE seasons (2016-2023 spreads, 2018-2023 totals: earlier totals are sparse),
pick the ridge penalty on a later slice of explore (2022-2023), then grade ONCE on the
HOLDOUT (2026-2027): out-of-sample R^2 against predicting zero (= trusting the close),
correlation, and the win rate / ROI at -110 of betting the predicted side when the
prediction clears a threshold. Also a univariate scan: every input's correlation with the
residual on explore and on holdout, so odd single signals get reported too.

    python -m lab.studies.model_residual            # spreads and totals
    python -m lab.studies.model_residual cover      # one target
"""
import math
import sys

import numpy as np

from lab.features import FEATURES, table
from lab.studies import model_daily
from lab.studies.model_review import proj

EXPLORE = {"cover": range(2016, 2024), "over": range(2018, 2024)}
TUNE = (2022, 2023)
HOLDOUT = (2026, 2027)
PAYOUT = 100 / 110


def dataset():
    rows = model_daily.games(range(2015, 2028), min_day=14)
    feats = {f["game_id"]: f for f in table(range(2015, 2028))}
    out = []
    for g in rows:
        f = feats.get(g["game_id"])
        if g["close_spread"] is None or f is None:
            continue
        # market lines only (see model_review.add_proj): numberFire / TeamRankings are models, and
        # ESPN's consensus line for neutral-site games is sign-flipped ~5% of the time
        if not (g["book"] == "DraftKings" or (g["book"] == "consensus" and not g["neutral"])):
            continue
        pm, pt = proj(g)
        x = {k: f.get(k) for k in FEATURES}
        cs, ct = g["close_spread"], g["close_total"]
        early = 1.0 if g["season_day"] < 45 else 0.0
        gap_m = pm + cs
        gap_t = pt - ct if ct is not None else None
        x.update({
            "gap_m": gap_m, "gap_m_sq": gap_m * abs(gap_m), "gap_m_early": gap_m * early,
            "gap_m_neutral": gap_m * g["neutral"], "gap_m_conf": gap_m * g["conf_game"],
            "gap_m_bigspread": gap_m * (abs(cs) >= 12), "gap_m_cube": gap_m ** 3 / 100,
            "proj_m": pm, "proj_t": pt, "h_games": g["h_g"], "a_games": g["a_g"],
            "rating_pace": g["h_t"] * g["a_t"] / g["lg_tempo"],
            "eff_sum": g["h_o"] + g["a_o"] - g["h_d"] - g["a_d"],
            "off_vs_def": (g["h_o"] - g["a_d"]) - (g["a_o"] - g["h_d"]),
            "tempo_gap": abs(g["h_t"] - g["a_t"]),
        })
        if gap_t is not None:
            x.update({"gap_t": gap_t, "gap_t_sq": gap_t * abs(gap_t), "gap_t_early": gap_t * early,
                      "gap_t_neutral": gap_t * g["neutral"], "gap_t_conf": gap_t * g["conf_game"],
                      "gap_t_pace": gap_t * (x["rating_pace"] - 68)})
        out.append({"season": g["season"], "x": x, "cover": g["margin"] + cs,
                    "over": g["total"] - ct if ct is not None else None})
    return out


def matrix(rows, names, mu=None, sd=None):
    X = np.array([[np.nan if r["x"].get(n) is None else float(r["x"][n]) for n in names] for r in rows])
    if mu is None:
        mu = np.nanmean(X, axis=0)
        sd = np.nanstd(X, axis=0)
        sd[~(sd > 0)] = 1.0
    X = np.where(np.isnan(X), mu, X)
    return (X - mu) / sd, mu, sd


def ridge(X, y, lam):
    n, k = X.shape
    A = np.hstack([np.ones((n, 1)), X])
    pen = lam * np.eye(k + 1)
    pen[0, 0] = 0
    return np.linalg.solve(A.T @ A + pen, A.T @ y)


def predict(X, b):
    return b[0] + X @ b[1:]


def grade(pred, y, label):
    r2 = 1 - np.sum((y - pred) ** 2) / np.sum(y ** 2)  # vs trusting the close (predict 0)
    corr = np.corrcoef(pred, y)[0, 1]
    cells = []
    for thr in (0.5, 1.0, 2.0):
        m = (abs(pred) >= thr) & (y != 0)
        if m.sum() < 20:
            continue
        win = np.mean(np.sign(pred[m]) == np.sign(y[m]))
        roi = win * PAYOUT - (1 - win)
        ci = 1.96 * math.sqrt(win * (1 - win) / m.sum())
        cells.append(f"|pred|>={thr}: {win:.1%}±{ci:.1%} n={m.sum()} ROI {roi:+.1%}")
    print(f"    {label:<26} R2 vs close {r2:+.4f}  corr {corr:+.3f}  " + "  ".join(cells))
    return r2


def scan(train, test, names, target):
    print(f"\n  Univariate: corr with {target} residual, explore vs holdout (|t|>=2 on both, same sign = HOLDS)")
    ys, yt = np.array([r[target] for r in train]), np.array([r[target] for r in test])
    found = []
    for n in names:
        a = np.array([np.nan if r["x"].get(n) is None else r["x"][n] for r in train], dtype=float)
        b = np.array([np.nan if r["x"].get(n) is None else r["x"][n] for r in test], dtype=float)
        ma, mb = ~np.isnan(a), ~np.isnan(b)
        if ma.sum() < 500 or mb.sum() < 200 or np.nanstd(a) == 0 or np.nanstd(b) == 0:
            continue
        ca = np.corrcoef(a[ma], ys[ma])[0, 1]
        cb = np.corrcoef(b[mb], yt[mb])[0, 1]
        ta, tb = ca * math.sqrt(ma.sum()), cb * math.sqrt(mb.sum())
        found.append((abs(ta), n, ca, ta, cb, tb, mb.sum()))
    found.sort(reverse=True)
    for _, n, ca, ta, cb, tb, nb in found[:15]:
        tag = "HOLDS" if abs(tb) >= 2 and np.sign(ca) == np.sign(cb) else "fades" if np.sign(ca) != np.sign(cb) else "weak"
        print(f"    {n:<22} explore r={ca:+.3f} (t={ta:+.1f})   holdout r={cb:+.3f} (t={tb:+.1f}, n={nb})  {tag}")
    held = [(n, ca, cb, tb) for _, n, ca, ta, cb, tb, nb in found if abs(ta) >= 2 and abs(tb) >= 2 and np.sign(ca) == np.sign(cb)]
    if held:
        print("    holds on both (|t|>=2): " + ", ".join(f"{n} ({ca:+.3f}/{cb:+.3f})" for n, ca, cb, tb in held))


def run(rows, target):
    gap = "gap_m" if target == "cover" else "gap_t"
    rows = [r for r in rows if r[target] is not None and r["x"].get(gap) is not None]
    train = [r for r in rows if r["season"] in EXPLORE[target]]
    test = [r for r in rows if r["season"] in HOLDOUT]
    print(f"\n=== {target}: explore {len(train)} games ({min(EXPLORE[target])}-{max(EXPLORE[target])}), "
          f"holdout {len(test)} (2026-2027) ===")
    names = sorted({k for r in rows[:2000] for k in r["x"]} - {"spread_move", "total_move", "open_spread",
                                                               "open_total"})  # moves need the open: none before 2026
    if target == "cover":
        names = [n for n in names if not n.startswith("gap_t")]
    scan(train, test, names, target)

    ys = np.array([r[target] for r in train])
    yt = np.array([r[target] for r in test])
    fit = [r for r in train if r["season"] not in TUNE]
    tune = [r for r in train if r["season"] in TUNE]
    print("\n  Models (fit on explore, graded on holdout once):")
    for label, cols in (("gap only", [gap]), ("gap + transforms", [n for n in names if n.startswith(gap)]),
                        ("all inputs", names)):
        Xf, mu, sd = matrix(fit, cols)
        Xv, _, _ = matrix(tune, cols, mu, sd)
        yf, yv = np.array([r[target] for r in fit]), np.array([r[target] for r in tune])
        best = min((np.sum((yv - predict(Xv, ridge(Xf, yf, lam))) ** 2), lam)
                   for lam in (1, 10, 100, 1000, 10000, 100000))[1]
        Xa, mu, sd = matrix(train, cols)
        b = ridge(Xa, ys, best)
        Xt, _, _ = matrix(test, cols, mu, sd)
        print(f"   {label} ({len(cols)} inputs, ridge {best:g}):")
        grade(predict(Xa, b), ys, "explore (in-sample)")
        grade(predict(Xt, b), yt, "HOLDOUT")
        if label == "all inputs":
            top = sorted(zip(abs(b[1:]), cols, b[1:]), reverse=True)[:12]
            print("    largest weights (per s.d.): " + ", ".join(f"{n} {w:+.2f}" for _, n, w in top))


def main():
    rows = dataset()
    for t in sys.argv[1:] or ("cover", "over"):
        run(rows, t)


if __name__ == "__main__":
    main()
