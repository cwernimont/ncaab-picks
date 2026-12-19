"""Model edge: can a better projection carry an edge the close doesn't have?

Four questions (lab/findings/2026-12-19-model-edge.md):
  weight   a day-of-season MODEL_WEIGHT schedule, fit walk-forward
  totals   a totals projection with pace interaction, 3P regression, FT rate, conference
           scoring and opponent-adjusted variance
  spread   four-factor projection, margin damping, 3P% luck regression in the ratings
  timing   the model's gap share at the open, the pregame line (snapshot history) and the close

Walk-forward everywhere: each test season is predicted by a model fit only on earlier seasons
(2016 on; 2024-25 have results but no lines, so they train and are never graded against a
line). Explore = test seasons 2017-2023 (consensus closing lines away from neutral sites),
holdout = 2026-2027 (DraftKings open and close, with prices).

    python -m lab.studies.model_edge                 # every section
    python -m lab.studies.model_edge spread totals   # some sections

Team factors (four factors, shooting, 3PA/FT rates) are season-to-date as of each morning,
shrunk 3 games toward the league and opponent-adjusted additively; cached in lab/out/factors/.
"""
import hashlib
import inspect
import math
import pickle
import sys
from collections import defaultdict
from datetime import date
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from lab.studies import model_daily
from lab.studies.model_review import MARKETS
from quant import config as C
from quant.data import gamelog
from quant.data.ratings import League, Rating
from quant.model import edge

OUT = Path(__file__).resolve().parent.parent / "out" / "factors"
SEASONS = range(2016, 2028)
TEST_EXPLORE = range(2017, 2024)
TEST_HOLDOUT = (2026, 2027)
MIN_DAY = 14
SHRINK_GAMES = 3.0

# Rate = num / den; offense from the team's box, defense from the opponent's.
FACTORS = ("efg", "tov", "orb", "ftr", "tpar", "tp", "twp", "ft", "ppp")


def _rates(me: np.ndarray, them: np.ndarray, poss: np.ndarray) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """me/them: arrays of summed box columns (pts fgm fga tpm tpa ftm fta orb drb to)."""
    pts, fgm, fga, tpm, tpa, ftm, fta, orb, drb, to = me
    return {"efg": (fgm + 0.5 * tpm, fga), "tov": (to, poss), "orb": (orb, orb + them[8]),
            "ftr": (fta, fga), "tpar": (tpa, fga), "tp": (tpm, tpa), "twp": (fgm - tpm, fga - tpa),
            "ft": (ftm, fta), "ppp": (pts, poss)}


BOX = ("pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb", "to")


def _poss(r, s):
    return r[f"{s}_fga"] - r[f"{s}_orb"] + r[f"{s}_to"] + 0.475 * r[f"{s}_fta"]


def season_factors(season: int) -> dict[str, dict]:
    """{date: {"teams": [...], "o": {factor: arr}, "d": {...}, "raw_d_tp", "tpa_d_pp", "g", "lg": {...}}}"""
    OUT.mkdir(parents=True, exist_ok=True)
    p = gamelog.path(season)
    h = hashlib.sha1((inspect.getsource(season_factors) + inspect.getsource(_rates) + repr(SHRINK_GAMES)
                      + f"{p.stat().st_size}:{p.stat().st_mtime_ns}").encode()).hexdigest()[:12]
    cache = OUT / f"{season}-{h}.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    rows = gamelog.load(season)
    teams = sorted({r["home"] for r in rows} | {r["away"] for r in rows})
    ix = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    me = np.zeros((10, n))
    them = np.zeros((10, n))
    poss = np.zeros(n)
    g = np.zeros(n)
    A = np.zeros((n, n))
    by_day = defaultdict(list)
    for r in rows:
        by_day[r["date"]].append(r)
    out = {}
    for d in sorted(by_day):
        if g.sum() > 0:
            ro, rd = _rates(me, them, poss), _rates(them, me, poss)
            lg = {f: ro[f][0].sum() / ro[f][1].sum() for f in FACTORS}
            with np.errstate(invalid="ignore", divide="ignore"):
                per_g = lambda den: np.where(g > 0, den / np.maximum(g, 1), den.sum() / g.sum())
                sh_o = {f: (ro[f][0] + SHRINK_GAMES * lg[f] * per_g(ro[f][1])) /
                           (ro[f][1] + SHRINK_GAMES * per_g(ro[f][1])) for f in FACTORS}
                sh_d = {f: (rd[f][0] + SHRINK_GAMES * lg[f] * per_g(rd[f][1])) /
                           (rd[f][1] + SHRINK_GAMES * per_g(rd[f][1])) for f in FACTORS}
            opp_mean = lambda x: np.where(g > 0, A @ x / np.maximum(g, 1), lg_f)
            adj_o, adj_d = {}, {}
            for f in FACTORS:
                lg_f = lg[f]
                o, dd = sh_o[f].copy(), sh_d[f].copy()
                for _ in range(8):
                    o_new = sh_o[f] - (opp_mean(dd) - lg_f)
                    d_new = sh_d[f] - (opp_mean(o) - lg_f)
                    o, dd = o_new, d_new
                adj_o[f], adj_d[f] = o.astype(np.float32), dd.astype(np.float32)
            out[d] = {"o": adj_o, "d": adj_d, "g": g.copy(), "lg": lg,
                      "raw_d_tp": sh_d["tp"].astype(np.float32), "raw_o_tp": sh_o["tp"].astype(np.float32),
                      "tpa_d_pp": (them[4] / np.maximum(poss, 1)).astype(np.float32),
                      "tpa_o_pp": (me[4] / np.maximum(poss, 1)).astype(np.float32)}
        for r in by_day[d]:
            hi, ai = ix[r["home"]], ix[r["away"]]
            ps = (_poss(r, "h") + _poss(r, "a")) / 2
            hb = np.array([r[f"h_{b}"] or 0 for b in BOX], float)
            ab = np.array([r[f"a_{b}"] or 0 for b in BOX], float)
            me[:, hi] += hb
            them[:, hi] += ab
            me[:, ai] += ab
            them[:, ai] += hb
            poss[hi] += ps
            poss[ai] += ps
            g[hi] += 1
            g[ai] += 1
            A[hi, ai] += 1
            A[ai, hi] += 1
    res = {"teams": ix, "days": out}
    cache.write_bytes(pickle.dumps(res))
    return res


def all_factors(seasons) -> dict[int, dict]:
    seasons = [s for s in seasons if gamelog.path(s).exists()]
    with Pool(min(4, len(seasons))) as pool:
        return dict(zip(seasons, pool.map(season_factors, seasons)))


# --- the frame -------------------------------------------------------------------------------

def frame() -> list[dict]:
    """model_daily rows (day 14+), plus each side's factors, actual possessions and market lines."""
    rows = model_daily.games(SEASONS, min_day=MIN_DAY)
    facs = all_factors(SEASONS)
    box = {}
    for s in SEASONS:
        for r in gamelog.load(s):
            box[r["game_id"]] = (_poss(r, "h") + _poss(r, "a")) / 2 * 40 / (40 + 5 * (r["periods"] - 2))
    out = []
    for g in rows:
        F = facs[g["season"]]
        day = F["days"].get(g["date"])
        if day is None:
            continue
        hi, ai = F["teams"][g["home"]], F["teams"][g["away"]]
        for side, i in (("h", hi), ("a", ai)):
            for f in FACTORS:
                g[f"{side}_o_{f}"] = float(day["o"][f][i])
                g[f"{side}_d_{f}"] = float(day["d"][f][i])
            g[f"{side}_fg"] = float(day["g"][i])
            g[f"{side}_tpa_d_pp"] = float(day["tpa_d_pp"][i])
            g[f"{side}_tpa_o_pp"] = float(day["tpa_o_pp"][i])
            g[f"{side}_raw_d_tp"] = float(day["raw_d_tp"][i])
            g[f"{side}_raw_o_tp"] = float(day["raw_o_tp"][i])
        g["lgf"] = day["lg"]
        g["act_poss"] = box.get(g["game_id"])
        market = g["book"] in MARKETS and not (g["book"] == "consensus" and g["neutral"])
        g["close_m"] = -g["close_spread"] if g["close_spread"] is not None and market else None
        g["close_t"] = g["close_total"] if market else None
        dk = g["book"] == "DraftKings"
        # ~1% of DK opening spreads (4.5% of totals) are for the other side or bad records:
        # drop openers more than 5 points from the close (as model_review does).
        g["open_m"] = (-g["open_spread"] if dk and g["open_spread"] is not None and g["close_spread"] is not None
                       and abs(g["open_spread"] - g["close_spread"]) <= 5 else None)
        g["open_t"] = (g["open_total"] if dk and g["open_total"] is not None and g["close_total"] is not None
                       and abs(g["open_total"] - g["close_total"]) <= 5 else None)
        out.append(g)
    add_variance(out)
    add_postseason(out)
    return out


def add_postseason(rows: list[dict]) -> None:
    """`late` (March-April) and `post_live` (edge.minor_postseason, the flag a snapshot can know)."""
    camp = {}
    for s in sorted({g["season"] for g in rows}):
        sel = edge.selection_sunday(s)
        camp[s] = [r for r in gamelog.load(s) if r["date"] > sel and not r["neutral"]]
    for g in rows:
        g["late"] = edge.is_late(g["date"])
        teams = edge.minor_post_teams(camp[g["season"]], g["season"], g["date"]) if g["late"] else set()
        g["post_live"] = edge.minor_postseason(g["season"], g["date"], g["home"], g["away"], g["neutral"], teams)


def add_variance(rows: list[dict]) -> None:
    """Opponent-adjusted variance: SD of each team's earlier (actual - projected) total and margin
    this season, projected by the base model from that morning's ratings. Point in time."""
    hist_t, hist_m = defaultdict(list), defaultdict(list)
    by_date = defaultdict(list)
    for g in rows:
        by_date[(g["season"], g["date"])].append(g)
    for key in sorted(by_date):
        day = by_date[key]
        for g in day:
            for side, team in (("h", g["home"]), ("a", g["away"])):
                ht, hm = hist_t[(g["season"], team)], hist_m[(g["season"], team)]
                g[f"{side}_sd_t"] = float(np.sqrt((np.sum(np.square(ht)) + 3 * 15 ** 2) / (len(ht) + 3)))
                g[f"{side}_sd_m"] = float(np.sqrt((np.sum(np.square(hm)) + 3 * 11 ** 2) / (len(hm) + 3)))
        for g in day:
            m0, t0 = base(g)
            for team, sgn in ((g["home"], 1), (g["away"], -1)):
                hist_t[(g["season"], team)].append(g["total"] - t0)
                hist_m[(g["season"], team)].append(sgn * (g["margin"] - m0))


# --- projections -----------------------------------------------------------------------------

def _pts(o_h, d_h, o_a, d_a, t_h, t_a, g, poss=None):
    k = 0.0 if g["neutral"] else C.HCA_EFF
    poss = t_h * t_a / g["lg_tempo"] if poss is None else poss
    hp = o_h * (1 + k) * d_a * (1 + k) / g["lg_eff"] * poss / 100
    ap = o_a * (1 - k) * d_h * (1 - k) / g["lg_eff"] * poss / 100
    return hp, ap, poss


def base(g):
    hp, ap, _ = _pts(g["h_o"], g["h_d"], g["a_o"], g["a_d"], g["h_t"], g["a_t"], g)
    return hp - ap, hp + ap


def luck(g, side, alpha_d, alpha_o, raw=False):
    """Points per 100 possessions of 3P% luck in a side's AdjO / AdjD, weighted by the share of
    the rating that is this season's games (the prior counts PRIOR_GAMES)."""
    lg_tp = g["lgf"]["tp"]
    w = g[f"{side}_fg"] / (g[f"{side}_fg"] + C.PRIOR_GAMES)
    pre = f"{side}_raw_" if raw else f"{side}_"
    ld = (g[f"{pre}d_tp"] - lg_tp) * g[f"{side}_tpa_d_pp"] * 300 * w
    lo = (g[f"{pre}o_tp"] - lg_tp) * g[f"{side}_tpa_o_pp"] * 300 * w
    return alpha_o * lo, alpha_d * ld


def proj_luck(g, alpha_d, alpha_o, raw=False):
    lo_h, ld_h = luck(g, "h", alpha_d, alpha_o, raw)
    lo_a, ld_a = luck(g, "a", alpha_d, alpha_o, raw)
    hp, ap, _ = _pts(g["h_o"] - lo_h, g["h_d"] - ld_h, g["a_o"] - lo_a, g["a_d"] - ld_a, g["h_t"], g["a_t"], g)
    return hp - ap, hp + ap


def exp_factor(g, off, f):
    """Expected factor for `off`'s offense in this matchup: its adj offense + opp adj defense - league."""
    dfn = "a" if off == "h" else "h"
    return g[f"{off}_o_{f}"] + g[f"{dfn}_d_{f}"] - g["lgf"][f]


FF = ("efg", "tov", "orb", "ftr")


def ff_ppp_features(g, off):
    return [exp_factor(g, off, f) for f in FF] + [exp_factor(g, off, "ft") * exp_factor(g, off, "ftr")]


def ols(X, y, ridge=0.0):
    XtX = X.T @ X + ridge * np.eye(X.shape[1])
    beta = np.linalg.solve(XtX, X.T @ y)
    return beta


def slope(x, y):
    """Through-origin slope of y on x with its standard error."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 30:
        return float("nan"), float("nan")
    b = (x @ y) / (x @ x)
    r = y - b * x
    se = math.sqrt((r @ r) / (len(x) - 1) / (x @ x))
    return b, se


# --- candidate models: each returns {name: (margin array, total array)} for test rows --------

def fit_predict(train: list[dict], test: list[dict]) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    preds = {}
    b_tr = np.array([base(g) for g in train])
    b_te = np.array([base(g) for g in test])
    y_m = np.array([g["margin"] for g in train], float)
    y_t = np.array([g["total"] for g in train], float)
    preds["base"] = (b_te[:, 0], b_te[:, 1])

    # Margin damping: actual = a*pm + b*(excess over c), c chosen on train.
    best = None
    for c in (8, 12, 16, 20):
        def X(bm):
            ex = np.sign(bm) * np.maximum(np.abs(bm) - c, 0)
            return np.column_stack([bm, ex])
        beta = ols(X(b_tr[:, 0]), y_m)
        err = np.mean(np.abs(X(b_tr[:, 0]) @ beta - y_m))
        if best is None or err < best[0]:
            best = (err, c, beta, X)
    _, c, beta, X = best
    preds["damp"] = (X(b_te[:, 0]) @ beta, b_te[:, 1])
    preds["_damp_params"] = (c, beta)

    # 3P% luck regression: grid of alphas fit on train MAE (margin + total).
    def luck_grid(raw):
        best = None
        for ad in (0.0, 0.25, 0.5, 0.75, 1.0):
            for ao in (0.0, 0.25, 0.5, 0.75, 1.0):
                p = np.array([proj_luck(g, ad, ao, raw) for g in train])
                err = np.mean(np.abs(p[:, 0] - y_m)) + np.mean(np.abs(p[:, 1] - y_t))
                if best is None or err < best[0]:
                    best = (err, ad, ao)
        return best[1], best[2]
    ad, ao = luck_grid(False)
    lk = np.array([proj_luck(g, ad, ao) for g in test])
    preds["luck3"] = (lk[:, 0], lk[:, 1])
    preds["_luck_params"] = (ad, ao)
    adr, aor = luck_grid(True)
    lkr = np.array([proj_luck(g, adr, aor, True) for g in test])
    preds["luck3raw"] = (lkr[:, 0], lkr[:, 1])
    preds["_luckraw_params"] = (adr, aor)

    # Four-factor projection: ppp ~ expected four factors (fit at game level on train, using
    # the matchup's expected factors, not the realised ones), times projected possessions.
    def ffX(rows):
        Xh = np.array([ff_ppp_features(g, "h") + [0.0 if g["neutral"] else 1.0] for g in rows])
        Xa = np.array([ff_ppp_features(g, "a") + [0.0 if g["neutral"] else -1.0] for g in rows])
        return Xh, Xa
    Xh, Xa = ffX(train)
    one = np.ones((len(train), 1))
    poss_tr = np.array([g["h_t"] * g["a_t"] / g["lg_tempo"] for g in train])
    ppp_y = np.concatenate([np.array([g["h_pts"] for g in train]) / poss_tr,
                            np.array([g["a_pts"] for g in train]) / poss_tr])
    beta_ff = ols(np.vstack([np.hstack([one, Xh]), np.hstack([one, Xa])]), ppp_y)
    Xh2, Xa2 = ffX(test)
    one2 = np.ones((len(test), 1))
    poss_te = np.array([g["h_t"] * g["a_t"] / g["lg_tempo"] for g in test])
    hp = np.hstack([one2, Xh2]) @ beta_ff * poss_te
    ap = np.hstack([one2, Xa2]) @ beta_ff * poss_te
    preds["ff"] = (hp - ap, hp + ap)
    # ... and stacked with the efficiency model (weights fit on train).
    hp_tr = np.hstack([one, Xh]) @ beta_ff * poss_tr
    ap_tr = np.hstack([one, Xa]) @ beta_ff * poss_tr
    wm = ols(np.column_stack([b_tr[:, 0], hp_tr - ap_tr]), y_m)
    wt = ols(np.column_stack([np.ones(len(train)), b_tr[:, 1], hp_tr + ap_tr]), y_t)
    preds["ff+eff"] = (np.column_stack([b_te[:, 0], hp - ap]) @ wm,
                       np.column_stack([np.ones(len(test)), b_te[:, 1], hp + ap]) @ wt)
    preds["_ff_weights"] = (wm, wt)

    # --- totals -----------------------------------------------------------------------------
    # Pace interaction: log(actual poss / league) on log tempos, their product and gap.
    def paceX(rows):
        lh = np.log(np.array([g["h_t"] / g["lg_tempo"] for g in rows]))
        la = np.log(np.array([g["a_t"] / g["lg_tempo"] for g in rows]))
        return np.column_stack([np.ones(len(rows)), lh, la, lh * la, np.abs(lh - la)])
    ok = np.array([g["act_poss"] is not None for g in train])
    lp = np.log(np.array([(g["act_poss"] or 1) / g["lg_tempo"] for g in train]))
    beta_p = ols(paceX(train)[ok], lp[ok])
    poss_hat = np.array([g["lg_tempo"] for g in test]) * np.exp(paceX(test) @ beta_p)
    pace_pts = np.array([_pts(g["h_o"], g["h_d"], g["a_o"], g["a_d"], g["h_t"], g["a_t"], g, ph)
                         for g, ph in zip(test, poss_hat)])
    preds["pace"] = (b_te[:, 0], pace_pts[:, 0] + pace_pts[:, 1])
    preds["_pace_beta"] = beta_p
    poss_hat_tr = np.array([g["lg_tempo"] for g in train]) * np.exp(paceX(train) @ beta_p)
    pace_tr = np.array([_pts(g["h_o"], g["h_d"], g["a_o"], g["a_d"], g["h_t"], g["a_t"], g, ph)
                        for g, ph in zip(train, poss_hat_tr)])

    # Conference scoring: mean residual of conference games by conference, shrunk (n/(n+300)).
    res = defaultdict(list)
    for g, t0 in zip(train, b_tr[:, 1]):
        if g["conf_game"] and g["h_conf"] == g["a_conf"]:
            res[g["h_conf"]].append(g["total"] - t0)
    conf_adj = {k: sum(v) / (len(v) + 300) for k, v in res.items()}
    def conf_feat(g):
        if g["conf_game"] and g["h_conf"] == g["a_conf"]:
            return conf_adj.get(g["h_conf"], 0.0)
        return 0.5 * (conf_adj.get(g["h_conf"], 0.0) + conf_adj.get(g["a_conf"], 0.0)) * 0.5

    # Totals regression on top of the pace projection: shooting mix, FT, 3P luck, conference, variance.
    def totX(rows, pace_tot, luck_tot):
        feats = []
        for g, pt_, lt in zip(rows, pace_tot, luck_tot):
            tpar = exp_factor(g, "h", "tpar") + exp_factor(g, "a", "tpar") - 2 * g["lgf"]["tpar"]
            tpar_gap = exp_factor(g, "a", "tpar") - exp_factor(g, "h", "tpar")
            ftr = exp_factor(g, "h", "ftr") + exp_factor(g, "a", "ftr") - 2 * g["lgf"]["ftr"]
            ft = g["h_o_ft"] + g["a_o_ft"] - 2 * g["lgf"]["ft"]
            sd = math.sqrt(g["h_sd_t"] ** 2 + g["a_sd_t"] ** 2)
            early = 1.0 if g["season_day"] < 45 else 0.0
            feats.append([1.0, pt_, lt - pt_, tpar * 100, tpar_gap * 100, ftr * 100, ft * 100,
                          conf_feat(g), sd - 21, early])
        return np.array(feats)
    lk_tr = np.array([proj_luck(g, ad, ao) for g in train])
    Xtr = totX(train, pace_tr[:, 0] + pace_tr[:, 1], lk_tr[:, 1])
    beta_t = ols(Xtr, y_t, ridge=10.0)
    Xte = totX(test, pace_pts[:, 0] + pace_pts[:, 1], lk[:, 1])
    preds["totals+"] = (lk[:, 0], Xte @ beta_t)
    preds["_tot_beta"] = beta_t
    # Conference alone, on top of base.
    ca_tr = np.array([conf_feat(g) for g in train])
    kc = ols(ca_tr[:, None], y_t - b_tr[:, 1])[0]
    preds["conf"] = (b_te[:, 0], b_te[:, 1] + kc * np.array([conf_feat(g) for g in test]))

    # Spread regression on top of luck3: four-factor gaps and home-court, ridge.
    def sprX(rows, lm):
        return np.column_stack([lm] + [[100 * (exp_factor(g, "h", f) - exp_factor(g, "a", f)) for g in rows]
                                       for f in FF])
    beta_s = ols(sprX(train, lk_tr[:, 0]), y_m, ridge=10.0)
    preds["spread+"] = (sprX(test, lk[:, 0]) @ beta_s, Xte @ beta_t)
    preds["_spr_beta"] = beta_s

    # The production spec (quant/model/edge.py): spread+ / totals+ without the variance term,
    # which needs every earlier game's morning projection and so can't be had live.
    params = {"luck": (ad, ao), "pace": tuple(float(x) for x in beta_p), "conf": conf_adj,
              "margin": (), "total": ()}
    Ftr = [edge_features(g, params) for g in train]
    Mtr = np.array([f[0] for f in Ftr])
    Ttr = np.array([f[1] for f in Ftr])
    params["margin"] = tuple(float(x) for x in ols(Mtr, y_m, ridge=10.0))
    params["total"] = tuple(float(x) for x in ols(Ttr, y_t, ridge=10.0))
    pr = np.array([edge_project(g, params) for g in test])
    preds["edge"] = (pr[:, 0], pr[:, 1])
    preds["_edge_params"] = params
    return preds


def _rating(g, side):
    return Rating(team=g["home" if side == "h" else "away"], conf=g[f"{side}_conf"], record="", rank=0,
                  adjoe=g[f"{side}_o"], adjde=g[f"{side}_d"], adjt=g[f"{side}_t"], barthag=0.0)


def _factors(g, side):
    return {"g": g[f"{side}_fg"], "o": {f: g[f"{side}_o_{f}"] for f in edge.FACTORS},
            "d": {f: g[f"{side}_d_{f}"] for f in edge.FACTORS},
            "tpa_o_pp": g[f"{side}_tpa_o_pp"], "tpa_d_pp": g[f"{side}_tpa_d_pp"]}


def _edge_args(g):
    return (_rating(g, "h"), _rating(g, "a"), League(eff=g["lg_eff"], tempo=g["lg_tempo"]), g["neutral"],
            _factors(g, "h"), _factors(g, "a"), g["lgf"], g["season_day"], g["conf_game"])


def edge_features(g, params):
    return edge.features(*_edge_args(g), params, g.get("late", False), g.get("post_live", False))


def edge_project(g, params):
    return edge.project(*_edge_args(g), params, g.get("late", False), g.get("post_live", False))


def walk_forward(rows: list[dict]) -> dict[int, dict]:
    by = defaultdict(list)
    for g in rows:
        by[g["season"]].append(g)
    out = {}
    for s in list(TEST_EXPLORE) + list(TEST_HOLDOUT):
        train = [g for t in SEASONS if t < s for g in by[t]]
        out[s] = fit_predict(train, by[s])
    return out


# --- grading ---------------------------------------------------------------------------------

def gaps(rows, pm, pt, which):
    """(model - line, actual - line) pairs for spreads and totals against `which` line."""
    sp, to = [], []
    for g, m, t in zip(rows, pm, pt):
        lm, lt = g[f"{which}_m"], g[f"{which}_t"]
        if lm is not None:
            sp.append((m - lm, g["margin"] - lm, g))
        if lt is not None:
            to.append((t - lt, g["total"] - lt, g))
    return sp, to


def side_win(pairs, min_gap=0.0):
    w = n = 0
    for x, y, _ in pairs:
        if abs(x) < min_gap or y == 0 or x == 0:
            continue
        n += 1
        w += (x > 0) == (y > 0)
    return w, n


def fmt_slope(pairs):
    if len(pairs) < 30:
        return f"{'n/a':>17}"
    b, se = slope([p[0] for p in pairs], [p[1] for p in pairs])
    return f"{b:+.3f} ±{1.96 * se:.3f}"


def section_models(rows, wf):
    by = defaultdict(list)
    for g in rows:
        by[g["season"]].append(g)
    names = [k for k in wf[TEST_HOLDOUT[0]] if not k.startswith("_")]
    print("\n== Walk-forward: MAE vs actual, and share of the gap vs the line that is real (slope, 95% CI) ==")
    print("   explore = test seasons 2017-23 (consensus close, no neutral sites); holdout = 2026-27 (DraftKings)")
    for part, seasons in (("explore", TEST_EXPLORE), ("holdout", TEST_HOLDOUT)):
        print(f"\n  [{part}]")
        print(f"  {'model':<9} {'mMAE':>6} {'tMAE':>6}   {'spread gap share @close':>23} {'win':>12}   "
              f"{'total gap share @close':>22} {'win':>12}   {'spr @open':>15} {'tot @open':>15}")
        for name in names:
            gs, pm, pt = [], [], []
            for s in seasons:
                gs += by[s]
                pm.append(wf[s][name][0])
                pt.append(wf[s][name][1])
            pm, pt = np.concatenate(pm), np.concatenate(pt)
            mm = np.mean(np.abs(pm - np.array([g["margin"] for g in gs])))
            tm = np.mean(np.abs(pt - np.array([g["total"] for g in gs])))
            sp, to = gaps(gs, pm, pt, "close")
            spo, too = gaps(gs, pm, pt, "open")
            ws, ns = side_win(sp, 3)
            wt, nt = side_win(to, 4)
            print(f"  {name:<9} {mm:>6.3f} {tm:>6.3f}   {fmt_slope(sp):>17} n={len(sp):<5}"
                  f" {ws / max(ns, 1):>6.1%}/{ns:<5} {fmt_slope(to):>17} n={len(to):<5} {wt / max(nt, 1):>6.1%}/{nt:<5}"
                  f" {fmt_slope(spo):>15} {fmt_slope(too):>15}")
    print("  win: model side at the close when |gap| >= 3 (spread) / 4 (total) points.")
    for s in TEST_HOLDOUT:
        p = wf[s]
        print(f"  fit for {s}: damping c={p['_damp_params'][0]} beta={np.round(p['_damp_params'][1], 3)};"
              f" 3P luck alpha_d={p['_luck_params'][0]} alpha_o={p['_luck_params'][1]};"
              f" raw-3P% alphas {p['_luckraw_params']}; ff+eff margin weights {np.round(p['_ff_weights'][0], 3)}")
        print(f"     pace beta (1, lh, la, lh*la, |lh-la|) {np.round(p['_pace_beta'], 3)}")
        print(f"     totals+ beta (1, pace_tot, luck, 3PAr, 3PAr gap, FTr, FT%, conf, sd, early) "
              f"{np.round(p['_tot_beta'], 3)}")
        print(f"     spread+ beta (luck margin, efg, tov, orb, ftr) {np.round(p['_spr_beta'], 3)}")


def seg_day(sd):
    return "<30" if sd < 30 else "30-60" if sd < 60 else "60-90" if sd < 90 else "90+"


def section_weight(rows, wf, model="base"):
    """Gap share by day-of-season bucket, and a walk-forward MODEL_WEIGHT schedule scored by the
    squared error of the blended margin  close + w * (model - close)  against the result."""
    by = defaultdict(list)
    for g in rows:
        by[g["season"]].append(g)
    print(f"\n== Day-of-season MODEL_WEIGHT schedule ({model}) ==")
    allp = {}
    for s in list(TEST_EXPLORE) + list(TEST_HOLDOUT):
        sp, to = gaps(by[s], wf[s][model][0], wf[s][model][1], "close")
        allp[s] = (sp, to)
    for market, k in (("spread", 0), ("total", 1)):
        print(f"  {market}: gap share by day of season, 95% CI")
        for part, seasons in (("explore", TEST_EXPLORE), ("holdout", TEST_HOLDOUT), ("2026", (2026,)), ("2027", (2027,))):
            cells = []
            for b in ("<30", "30-60", "60-90", "90+"):
                ps = [p for s in seasons for p in allp[s][k] if seg_day(p[2]["season_day"]) == b]
                cells.append(f"{b}: {fmt_slope(ps)} (n={len(ps)})")
            print(f"    {part:<8} " + "  ".join(cells))
    # Walk-forward schedule: weights per bucket fit on earlier test seasons only, clipped [0, 0.5].
    print("  walk-forward schedule vs constant weights: mean squared error of the blended number")
    for market, k in (("spread", 0), ("total", 1)):
        res = defaultdict(list)
        order = list(TEST_EXPLORE) + list(TEST_HOLDOUT)
        for i, s in enumerate(order):
            prior = order[:i]
            if not prior:
                continue
            w = {}
            for b in ("<30", "30-60", "60-90", "90+"):
                ps = [p for t in prior for p in allp[t][k] if seg_day(p[2]["season_day"]) == b]
                bb, _ = slope([p[0] for p in ps], [p[1] for p in ps]) if len(ps) >= 30 else (0.0, 0)
                w[b] = min(max(bb, 0.0), 0.5)
            part = "holdout" if s in TEST_HOLDOUT else "explore"
            for x, y, g in allp[s][k]:
                b = seg_day(g["season_day"])
                for name, ww in (("w=0", 0.0), ("w=0.05", 0.05), ("schedule", w[b])):
                    res[(part, name, b)].append((y - ww * x) ** 2)
                    res[(part, name, "all")].append((y - ww * x) ** 2)
            if s in TEST_HOLDOUT:
                print(f"    {market} weights fit before {s}: " + ", ".join(f"{b} {v:.3f}" for b, v in w.items()))
        for part in ("explore", "holdout"):
            for b in ("all", "90+"):
                base0 = np.mean(res[(part, "w=0", b)])
                cells = [f"{name} {np.mean(res[(part, name, b)]) - base0:+.4f}" for name in ("w=0.05", "schedule")]
                print(f"    {market} {part:<8} {b:<4} MSE vs trusting the close (w=0: {base0:.2f}): " + "  ".join(cells)
                      + f"  n={len(res[(part, 'w=0', b)])}")


def section_timing(rows, wf, model="base"):
    print(f"\n== Entry timing ({model}): gap share at the DraftKings open vs the close, 2026-27 ==")
    by = defaultdict(list)
    for g in rows:
        by[g["season"]].append(g)
    for s in TEST_HOLDOUT:
        for which in ("open", "close"):
            sp, to = gaps(by[s], wf[s][model][0], wf[s][model][1], which)
            ws, ns = side_win(sp, 3)
            wt, nt = side_win(to, 4)
            print(f"  {s} {which:<6} spread {fmt_slope(sp)} n={len(sp):<5} side@3+ {ws}/{ns} {ws / max(ns, 1):.1%}"
                  f"   total {fmt_slope(to)} n={len(to):<5} side@4+ {wt}/{nt} {wt / max(nt, 1):.1%}")
    # Pregame line (snapshot history): count what exists.
    from quant.data import snapshots
    n = 0
    for p in sorted(C.SNAPSHOTS.glob("*.json")):
        import json
        snap = json.loads(p.read_text())
        for rec in snap["games"].values():
            if rec.get("result") and snapshots.pregame_line(rec):
                n += 1
    print(f"  pregame line ({C.PREGAME_MINUTES} min before tip) on finished games in snapshots: n={n}")


def section_seasons(rows, wf, models=("base", "luck3", "edge")):
    by = defaultdict(list)
    for g in rows:
        by[g["season"]].append(g)
    print("\n== Per test season: margin / total MAE and gap share at the close ==")
    for s in list(TEST_EXPLORE) + list(TEST_HOLDOUT):
        cells = []
        for m in models:
            pm, pt = wf[s][m]
            mm = np.mean(np.abs(pm - np.array([g["margin"] for g in by[s]])))
            tm = np.mean(np.abs(pt - np.array([g["total"] for g in by[s]])))
            sp, to = gaps(by[s], pm, pt, "close")
            cells.append(f"{m} {mm:.2f}/{tm:.2f} spr {fmt_slope(sp)} tot {fmt_slope(to)}")
        print(f"  {s}  " + " | ".join(cells))


def _profit(won, price):
    if won is None:
        return 0.0
    if not won:
        return -1.0
    price = price or -110
    return price / 100 if price > 0 else 100 / -price


def section_bets(rows, wf, models=("base", "luck3", "spread+", "edge"), clean=False):
    """Bet the model's side at DraftKings' real prices, open and close, 2026-27.
    No close-based cleaning at the open here (that would peek): skip a game only when the
    model is more than MAX_RAW_EDGE from the line, as the desk does."""
    by = defaultdict(list)
    for g in rows:
        by[g["season"]].append(g)
    print("\n== Model side at DraftKings prices (W-L, win%, ROI per unit, mean CLV in points), "
          + ("openers > 5 pts from the close dropped (peeks: shows bad records aren't the edge) ==" if clean
             else "no close-based filters =="))
    for m in models:
        for which in ("open", "close"):
            for market, lo_list in (("spread", (2, 3, 4)), ("total", (3, 4, 6))):
                for lo in lo_list:
                    cells = []
                    W = L = 0
                    U = 0.0
                    for s in TEST_HOLDOUT:
                        pm, pt = wf[s][m]
                        w = l = 0
                        u = 0.0
                        clv = []
                        for g, mm, tt in zip(by[s], pm, pt):
                            if g["book"] != "DraftKings":
                                continue
                            if market == "spread":
                                line = g[f"{which}_spread"]
                                if line is None or abs(line) > C.MAX_ABS_SPREAD or g["close_spread"] is None:
                                    continue
                                if clean and abs(line - g["close_spread"]) > 5:
                                    continue
                                gap = mm + line
                                if abs(gap) < lo or abs(gap) > C.MAX_RAW_EDGE["spread"]:
                                    continue
                                home = gap > 0
                                v = (g["margin"] + line) * (1 if home else -1)
                                price = g[f"{which}_home_price"] if home else g[f"{which}_away_price"]
                                c = (line - g["close_spread"]) * (1 if home else -1)
                            else:
                                line = g[f"{which}_total"]
                                if line is None or g["close_total"] is None:
                                    continue
                                if clean and abs(line - g["close_total"]) > 5:
                                    continue
                                gap = tt - line
                                if abs(gap) < lo or abs(gap) > C.MAX_RAW_EDGE["total"]:
                                    continue
                                over = gap > 0
                                v = (g["total"] - line) * (1 if over else -1)
                                price = g[f"{which}_over_price"] if over else g[f"{which}_under_price"]
                                c = (g["close_total"] - line) * (1 if over else -1)
                            if v == 0:
                                continue
                            won = v > 0
                            clv.append(c)
                            w += won
                            l += not won
                            u += _profit(won, price)
                        n = w + l
                        W, L, U = W + w, L + l, U + u
                        cells.append(f"{s}: {w}-{l} {w / max(n, 1):.1%} ROI {u / max(n, 1):+.1%} CLV {np.mean(clv) if clv else 0:+.2f}")
                    N = max(W + L, 1)
                    ci = 1.96 * math.sqrt(W / N * (1 - W / N) / N)
                    cells.append(f"both: {W / N:.1%} ±{ci:.1%} ROI {U / N:+.1%} n={W + L}")
                    print(f"  {m:<8} {which:<5} {market:<6} gap>={lo:<2} " + "   ".join(cells))


def section_fit(rows, seasons=range(2016, 2027)):
    """Production coefficients: the edge spec fit on every game of `seasons` (2027 left out)."""
    train = [g for g in rows if g["season"] in seasons]
    p = fit_predict(train, train[:5])["_edge_params"]
    r = lambda v: tuple(round(x, 4) for x in v)
    print("\n== quant/model/edge.py PARAMS, fit on", f"{min(seasons)}-{max(seasons)}", "==")
    print("PARAMS = {")
    print(f'    "luck": {p["luck"]},')
    print(f'    "pace": {r(p["pace"])},')
    print(f'    "margin": {r(p["margin"])},')
    print(f'    "total": {r(p["total"])},')
    print('    "conf": {' + ", ".join(f'"{k}": {v:.3f}' for k, v in sorted(p["conf"].items())) + "},")
    print("}")
    # Parity: the live engine (stdlib, quant.model.edge.team_factors) vs the study's numpy one.
    rows27 = gamelog.load(2027)
    day = sorted({x["date"] for x in rows27})[30]
    live, lgf = edge.team_factors(rows27, day)
    gs = [g for g in rows if g["date"] == day]
    worst = 0.0
    for g in gs:
        for side, team in (("h", g["home"]), ("a", g["away"])):
            for f in edge.FACTORS:
                worst = max(worst, abs(live[team]["o"][f] - g[f"{side}_o_{f}"]),
                            abs(live[team]["d"][f] - g[f"{side}_d_{f}"]))
    print(f"  parity on {day}: {len(gs)} games, largest factor difference live vs study {worst:.2e}")


def main():
    want = sys.argv[1:] or ["models", "seasons", "weight", "timing", "bets"]
    rows = frame()
    print(f"{len(rows)} games (day {MIN_DAY}+), seasons {min(g['season'] for g in rows)}-{max(g['season'] for g in rows)}")
    wf = walk_forward(rows) if want != ["fit"] else None
    if "models" in want:
        section_models(rows, wf)
    if "weight" in want:
        for m in ("base", "edge"):
            section_weight(rows, wf, m)
    if "fit" in want:
        section_fit(rows)
        return
    if "seasons" in want:
        section_seasons(rows, wf)
    if "bets" in want:
        section_bets(rows, wf)
        section_bets(rows, wf, clean=True)
    if "timing" in want:
        for m in ("base", "edge"):
            section_timing(rows, wf, m)


if __name__ == "__main__":
    main()
