"""Test W: better weights inside the season's ratings. Registered in lab/IDEAS.md (2026-12-23); same file on both desks.

The live ratings (quant/data/ratings.py) are rebuilt here in numpy with extra knobs, every game is projected from the ratings of its own
morning, and the live margin and total formulas (quant/model/edge.py) are refit to each version. The content of the preseason prior (the
committed quant/data/priors/<season>.csv) never changes: only how much it weighs and how it fades. This text was written before any run.

    python -m lab.studies.rating_weights check      # does this harness reproduce the live projections with the live settings?
    python -m lab.studies.rating_weights explore    # the steps below, explore seasons only; saves the choice in lab/out/rating_weights.json
    python -m lab.studies.rating_weights holdout    # the one chosen combination, 2024-2027, once

SEASONS. Explore: NBA 2019-2023, NCAAB 2018-2023. Holdout: 2024-2027. All games with both teams rated, from the first day.
MEASURE. Squared error of the margin (pace knobs: of the total). On explore, each season is projected with formula coefficients fit on the
other explore seasons, for the live settings too. NCAAB formulas are fit on games from day 14 (as live) and graded on all.
ORDER. Greedy, from the live setting: each step tries its grid on top of what earlier steps kept; its effect alone from live is shown too.
KEEP RULE. A step keeps its best setting only if the pooled error is lower than the carried one and lower in a majority of the seasons it
changes (3 of 5, 4 of 6; 3 of 4 when NBA 2019, which has no prior, can't change). A best value at the end of a size grid extends that grid once.

  1a prior, offense and defense together: size in games x fade. Weight of the prior = size x 0.5^(team's games / half-life).
     NBA size 5, 10*, 15, 20, 30; half-life none*, 40, 20, 10 games. NCAAB size 3, 5*, 8, 12, 16; half-life none*, 20, 10, 5.
  1b prior size apart: offense and defense each x 0.5, 0.7, 1*, 1.4, 2 of the size kept in 1a (25 pairs).
  1c prior for pace: size x 0.25, 0.5, 1*, 1.5, 2.5 of live, x the same half-lives. Judged on the total.
  2a recency, offense and defense together: live*, none, (60,120,.6), (20,60,.5), (10,40,.4), or a plain half-life of 180, 90, 45 days.
  2b recency apart: offense x defense, each from {kept in 2a, none, half-life 180, 90, 45}.
  2c recency for pace: the list of 2a plus a half-life of 20. Judged on the total.
  3  blowouts: the part of a game's margin past a cap counts x 0.5 or x 0. Raw: cap 15, 20, 25 points. Surprise: cap 10, 15, 20, 25 points
     per 100 possessions on the margin minus what the ratings expected (a second solve), so a favorite winning big as expected is not damped.
  4a 3-point luck: a share of (3P% minus the league's) x attempts x 3 comes out of the points a team scored (0, .25, .5, .75) and allowed (same).
     NCAAB: crossed with the share the live formula takes out later (0, .25, .5*, offense = defense), so luck is not removed twice.
  4b free-throw luck: the same with free throws, scored 0, .25, .5 x allowed 0, .5, 1.
  4c shrink toward the team's own season instead of the league: the game's 3P% (made and allowed) becomes the season's so far, itself shrunk by
     K = 10, 30 or 80 games' worth of league-average attempts.
  5a strength of schedule: opponent adjustment to the power 0.7, 0.8, 0.9, 1*, 1.1.
  5b mismatches count less: a game's weight x 1 / (1 + (gap / G)^2), gap = difference in net rating (second solve). NBA G 10, 15, 20; NCAAB 20, 30, 40.
  6a home court, one number: NBA .003, .004, .005*, .006, .007; NCAAB .008, .010, .011, .012*, .013, .014.
  6b home court that follows the season: the fixed number counted as N = 300, 1000, 3000 games, then this season's home results so far.
  7  drop-one: each kept piece is set back to live inside the combination; if explore gets better without it, it goes. What is left is carried.

HOLDOUT, once: the carried combination, formula fit on all explore games, against the live settings with the live formula as it stands. PASS (registered):
lower squared error of the margin, 95% range (whole days resampled) wholly below zero, lower in at least 3 of 4 seasons, and the total's error
not higher by a range wholly above zero. For NCAAB the live formula was itself fit on 2016-2026, which helps the baseline; the fair pair (both
refit on explore) is printed beside it but does not decide. Also printed: by season, by part of season (first 60 days, 60-119, 120+), and the gap
share (slope of result minus line on projection minus line) at consensus closes to 2023 and DraftKings' open and close in 2026-27.

MADE AFTER THE FIRST RUN (NBA explore, steps 1a to 4a seen, then a crash; no holdout game opened): (1) offense and defense weighed differently have
no common level when no prior holds it (NBA 2019), so the solver ran away; the level is now pinned to the league average in that case (after the
second run: for each group of teams that have played each other, which matters in October 2019; and a schedule power above 1 waits until every team
has 10 games when there is no prior). (2) The size
grid's "extend once" now covers every grid with an end that won: half-lives (one half shorter), prior sizes in 1b and 1c, recency (NBA: 2a 30 and 20
days, 2c 10 and 5) and the surprise cap (30, 35, 40). (3, after the third
run, holdout still closed) In a season with no prior (NBA 2019 only) games are fit and graded once both teams have played 10: the live ratings always start
from a prior, and 31 games between teams with 0 to 2 games behind them were deciding steps 4c and 5a. (4) The harness now treats a college team new to D1 and a changed conference as live does.
"""
import json
import math
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
from scipy.sparse.csgraph import connected_components

from quant import config as C
from quant.data import gamelog, ratings as rt
from quant.model import edge

NBA = C.SPORT == "nba"
OUT = Path(__file__).resolve().parent.parent / "out"
EXPLORE = list(range(2019 if NBA else 2018, 2024))
HOLDOUT = [2024, 2025, 2026, 2027]
MIN_TEAMS = 30 if NBA else 1
FTA = 0.44 if NBA else 0.475
FIT_DAY = 0 if NBA else 14
TOL = 1e-5
LIVE_K = C.HCA_EFF
LIVE = {"no": C.PRIOR_GAMES, "nd": C.PRIOR_GAMES, "nt": C.PRIOR_GAMES, "h": None, "ht": None,  # prior sizes; half-lives in games
        "ro": C.RECENCY, "rd": C.RECENCY, "rt": C.RECENCY_TEMPO,  # a curve (full, floor day, floor), a half-life in days, or None
        "blow": None, "a3": (0.0, 0.0), "aft": (0.0, 0.0), "k3": None,  # ("raw"|"surprise", cap, slope); shares; K games
        "gamma": 1.0, "mis": None, "hca": LIVE_K, "hn": None, "fl": 0.5}  # fl: the NCAAB formula's own luck share


# --- one season's games as arrays ---------------------------------------------------------------

class Season:
    def __init__(self, season):
        rows = sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"]))
        self.season, self.rows, prior = season, rows, rt.load_prior(season)
        names = sorted({r["home"] for r in rows} | {r["away"] for r in rows} | set(prior))
        self.ix = ix = {t: i for i, t in enumerate(names)}
        self.n = len(names)
        self.has = np.array([t in prior for t in names])
        self.prior = {k: np.array([prior[t][k] if t in prior else 0.0 for t in names]) for k in ("adjoe", "adjde", "adjt")}
        self.day = np.array([date.fromisoformat(r["date"]).toordinal() for r in rows])
        self.h, self.a = (np.array([ix[r[s]] for r in rows]) for s in ("home", "away"))
        self.v = np.array([0 if r["neutral"] else 1 for r in rows])
        self.box = np.array([r.get("h_fga") is not None for r in rows])
        col = lambda k: np.array([r[k] or 0 for r in rows], float)  # noqa: E731
        self.c = {f"{s}_{k}": col(f"{s}_{k}") for s in "ha" for k in ("pts", "fga", "orb", "to", "fta", "ftm", "tpa", "tpm")}
        ps = lambda s: self.c[f"{s}_fga"] - self.c[f"{s}_orb"] + self.c[f"{s}_to"] + FTA * self.c[f"{s}_fta"]  # noqa: E731
        self.poss = np.where(self.box, (ps("h") + ps("a")) / 2, 1.0)
        per = np.array([r["periods"] for r in rows], float)
        self.pace = self.poss * (48 / (48 + 5 * np.maximum(per - 4, 0)) if NBA else 40 / (40 + 5 * (per - 2)))
        self.margin, self.total = self.c["h_pts"] - self.c["a_pts"], self.c["h_pts"] + self.c["a_pts"]
        self.sday = self.day - self.day[0]


_S = {}


def load(season) -> Season:
    if season not in _S:
        _S[season] = Season(season)
    return _S[season]


def weight(age, curve):
    if curve is None:
        return np.ones(len(age))
    if not isinstance(curve, (tuple, list)):
        return 0.5 ** (age / curve)
    full, end, floor = curve
    return np.where(age <= full, 1.0, np.maximum(floor, 1 - (1 - floor) * (age - full) / (end - full)))


def solve(mo, md, bo, bd, so, sd, o, d, act, pin, gamma, lg, level):
    """Fixed point of quant.data.ratings._solve; mo[t, x] = sum of weight x raw offense x (league / 1) against opponent x."""
    g = 1.0 - gamma
    if level:  # one level per group of teams linked by games
        k, grp = connected_components(mo > 0, directed=False)
        size = np.maximum(np.bincount(grp, act, k), 1)
    for _ in range(500):
        x, y = 1 / d, 1 / o
        if g:
            x, y = x ** gamma * lg ** -g, y ** gamma * lg ** -g
        no, nd = np.sqrt(o * (bo + mo @ x) / so), np.sqrt(d * (bd + md @ y) / sd)
        if level:
            no, nd = no * lg / np.maximum(np.bincount(grp, no * act, k) / size, 1e-9)[grp], nd * lg / np.maximum(np.bincount(grp, nd * act, k) / size, 1e-9)[grp]
        elif pin:
            c = math.sqrt(nd[act].sum() / no[act].sum())
            no, nd = no * c, nd / c
        moved = max(np.abs(no - o)[act].max(), np.abs(nd - d)[act].max())
        o, d = np.where(act, no, o), np.where(act, nd, d)
        if moved < TOL:
            break
    return o, d


def rate(season, K):
    """Every game's morning ratings under settings K: dict of arrays, one entry per game of the season."""
    S = load(season)
    n, N = S.n, len(S.rows)
    out = {k: np.full(N, np.nan) for k in ("ho", "hd", "ht", "hg", "ao", "ad", "at", "ag", "le", "lt", "k", "whd", "who", "wao", "wad")}
    o = np.where(S.has, S.prior["adjoe"], np.nan)
    d = np.where(S.has, S.prior["adjde"], np.nan)
    t = np.where(S.has, S.prior["adjt"], np.nan)
    H, A, V, c = S.h, S.a, S.v, S.c
    lg = None
    hs = hn = 0.0
    for day in np.unique(S.day):
        i0, i1 = np.searchsorted(S.day, [day, day + 1])
        m = np.flatnonzero(S.box[:i0])
        h, a, v = H[m], A[m], V[m]
        k = K["hca"] if K["hn"] is None else (K["hn"] * K["hca"] + hs) / (K["hn"] + hn)
        T, X = np.concatenate([h, a]), np.concatenate([a, h])
        ven = np.concatenate([v, -v])
        g = np.bincount(T, minlength=n).astype(float)
        act = S.has | (g > 0)
        if act.any():
            if len(m):
                poss = S.poss[m]
                tot, tposs = S.total[m].sum(), 2 * poss.sum()
                le, lt = 100 * tot / tposs, S.pace[m].mean()
            else:
                le, lt = S.prior["adjoe"][S.has].mean(), S.prior["adjt"][S.has].mean()
            o, d, t = (np.where(act & np.isnan(x), y, x) for x, y in ((o, le), (d, le), (t, lt)))
            fade = lambda size, half: np.where(S.has, size * (1.0 if half is None else 0.5 ** (g / half)), 0.0)  # noqa: E731
            no, nd, nt = fade(K["no"], K["h"]), fade(K["nd"], K["h"]), fade(K["nt"], K["ht"])
            pin = not S.has.any() or K["h"] is not None or min(K["no"], K["nd"]) < 1
            level = pin and (K["ro"] != K["rd"] or K["a3"][0] != K["a3"][1] or K["aft"][0] != K["aft"][1] or bool(K["k3"]))
            gamma = min(K["gamma"], 1.0) if not S.has.any() and g[act].min() < 10 else K["gamma"]
            idx, fix = T * n + X, lambda z: np.where(act, z, 1.0)
            if len(m):
                age = np.tile(day - S.day[m], 2).astype(float)
                pp = np.concatenate([poss, poss])
                pts = np.concatenate([c["h_pts"][m], c["a_pts"][m]])
                L = {}
                for kind, sh, val, mk, at in (("3", K["a3"], 3.0, "tpm", "tpa"), ("f", K["aft"], 1.0, "ftm", "fta")):
                    if not any(sh):
                        continue
                    made, att = np.concatenate([c["h_" + mk][m], c["a_" + mk][m]]), np.concatenate([c["h_" + at][m], c["a_" + at][m]])
                    p = made.sum() / att.sum()
                    po = pd = p
                    if kind == "3" and K["k3"]:
                        extra = K["k3"] * att.mean()
                        po = ((np.bincount(T, made, n) + extra * p) / (np.bincount(T, att, n) + extra))[T]
                        pd = ((np.bincount(X, made, n) + extra * p) / (np.bincount(X, att, n) + extra))[X]
                    L[kind] = (sh[0] * val * (made - att * po), sh[1] * val * (made - att * pd))
                of = pts - sum(x[0] for x in L.values())        # what the team scored, luck out of its offense
                al = pts - sum(x[1] for x in L.values())        # the same points as its opponent's defense sees them
                half = len(m)
                oe, de = 100 * of / pp, 100 * np.concatenate([al[half:], al[:half]]) / pp
                if K["blow"] and K["blow"][0] == "raw":
                    _, cap, sl = K["blow"]
                    mg = np.concatenate([S.margin[m], -S.margin[m]])
                    ex = (1 - sl) * (mg - np.clip(mg, -cap, cap)) * 100 / pp / 2
                    oe, de = oe - ex, de + ex
                hf, hfo = (1 + k * ven) ** 2, (1 - k * ven) ** 2
                wo, wd, wt = weight(age, K["ro"]), weight(age, K["rd"]), weight(age, K["rt"])

                def run(oe, de, wo, wd, o, d):
                    mo = np.bincount(idx, wo * oe / hf * le, n * n).reshape(n, n)
                    md = np.bincount(idx, wd * de / hfo * le, n * n).reshape(n, n)
                    so, sd = no + np.bincount(T, wo, n), nd + np.bincount(T, wd, n)
                    return solve(mo, md, no * S.prior["adjoe"], nd * S.prior["adjde"], fix(so), fix(sd), fix(o), fix(d), act, pin, gamma, le, level)
                o1, d1 = run(oe, de, wo, wd, o, d)
                if K["mis"] or (K["blow"] and K["blow"][0] == "surprise"):
                    if K["mis"]:
                        gap = (o1[T] - d1[T]) - (o1[X] - d1[X])
                        q = 1 / (1 + (gap / K["mis"]) ** 2)
                        wo, wd = wo * q, wd * q
                    if K["blow"]:
                        _, cap, sl = K["blow"]
                        r = (oe - de) - (o1[T] * d1[X] * hf - o1[X] * d1[T] * hfo) / le
                        ex = (1 - sl) * (r - np.clip(r, -cap, cap)) / 2
                        oe, de = oe - ex, de + ex
                    o1, d1 = run(oe, de, wo, wd, o1, d1)
                o, d = np.where(act, o1, np.nan), np.where(act, d1, np.nan)
                mt = np.bincount(idx, wt * np.tile(S.pace[m], 2) * lt, n * n).reshape(n, n)
                st, bt, t1 = fix(nt + np.bincount(T, wt, n)), nt * S.prior["adjt"], fix(t)
                for _ in range(500):
                    t2 = np.where(act, np.sqrt(t1 * (bt + mt @ (1 / t1)) / st), 1.0)
                    done, t1 = np.abs(t2 - t1).max() < TOL, t2
                    if done:
                        break
                t = np.where(act, t1, np.nan)
            if act.sum() >= MIN_TEAMS:
                lg = (np.nanmean(o), np.nanmean(t))
        if lg is None:
            continue
        j = slice(i0, i1)
        for s, q in (("h", H[j]), ("a", A[j])):
            out[s + "o"][j], out[s + "d"][j], out[s + "t"][j] = o[q], d[q], t[q]
            out[s + "g"][j] = g[q]
            if act.any():
                for side in "od":  # the share of the rating that is this season's (NCAAB luck term; live counts the prior for every team)
                    w = K["n" + side] * (1.0 if K["h"] is None else 0.5 ** (g[q] / K["h"]))
                    out["w" + s + side][j] = g[q] / (g[q] + w)
        out["le"][j], out["lt"][j], out["k"][j] = lg[0], lg[1], k
        if K["hn"] is not None:
            q = np.arange(i0, i1)[(V[j] == 1) & S.box[j]]
            exp = (o[H[q]] * d[A[q]] - o[A[q]] * d[H[q]]) / lg[0]
            x = (100 * S.margin[q] / S.poss[q] - exp) / (4 * lg[0])
            x = x[~np.isnan(x)]
            hs, hn = hs + x.sum(), hn + len(x)
    out["ok"] = ~np.isnan(out["ho"] + out["ao"] + out["le"])
    return out


# --- the live formulas, as arrays ----------------------------------------------------------------

def points(R, po, lo=(0, 0, 0, 0)):
    k = np.where(R["v"], R["k"], 0.0)
    hp = (R["ho"] - lo[0]) * (1 + k) * (R["ad"] - lo[3]) * (1 + k) / R["le"] * po / 100
    ap = (R["ao"] - lo[2]) * (1 - k) * (R["hd"] - lo[1]) * (1 - k) / R["le"] * po / 100
    return hp, ap


_STATIC = {}


def static(season):
    """What a game's projection needs besides the ratings; the same for every setting."""
    if season in _STATIC:
        return _STATIC[season]
    S = load(season)
    f = {"v": S.v == 1, "margin": S.margin, "total": S.total, "day": S.day, "sday": S.sday, "season": np.full(len(S.rows), season)}
    if NBA:
        last, hr, ar = {}, [], []
        for r, dd in zip(S.rows, S.day):
            for t, z in ((r["home"], hr), (r["away"], ar)):
                z.append(edge.REST_CAP if t not in last else dd - last[t][-1] - 1)
            for t in (r["home"], r["away"]):
                last.setdefault(t, []).append(dd)
        hr, ar = np.array(hr, float), np.array(ar, float)
        f["hb"], f["ab"] = (hr == 0) * 1.0, (ar == 0) * 1.0
        f["rest"] = np.minimum(hr, edge.REST_CAP) - np.minimum(ar, edge.REST_CAP)
        f["po"] = np.array([r["season_type"] == 3 for r in S.rows]) * 1.0
        f["fok"] = np.ones(len(S.rows), bool)
    else:
        from lab.studies.model_edge import season_factors
        F = season_factors(season)
        order = [F["teams"].get(t, -1) for t in S.ix]
        N = len(S.rows)
        for s in "ha":
            for x in "od":
                for q in edge.FACTORS:
                    f[f"{s}{x}_{q}"] = np.zeros(N)
                f[f"{s}{x}_tpa"] = np.zeros(N)
        for q in edge.FACTORS:
            f["l_" + q] = np.zeros(N)
        f["fok"] = np.zeros(N, bool)
        order = np.array(order)
        for day in np.unique(S.day):
            D = F["days"].get(date.fromordinal(int(day)).isoformat())
            if D is None:
                continue
            j = slice(*np.searchsorted(S.day, [day, day + 1]))
            f["fok"][j] = True
            for s, q0 in (("h", S.h[j]), ("a", S.a[j])):
                q = order[q0]
                for fac in edge.FACTORS:
                    f[f"{s}o_{fac}"][j], f[f"{s}d_{fac}"][j] = D["o"][fac][q], D["d"][fac][q]
                f[f"{s}o_tpa"][j], f[f"{s}d_tpa"][j] = D["tpa_o_pp"][q], D["tpa_d_pp"][q]
            for fac in edge.FACTORS:
                f["l_" + fac][j] = D["lg"][fac]
        sel = edge.selection_sunday(season)
        camp = [r for r in S.rows if r["date"] > sel and not r["neutral"]]
        late = np.array([edge.is_late(r["date"]) for r in S.rows])
        minor = [edge.minor_postseason(season, r["date"], r["home"], r["away"], r["neutral"], edge.minor_post_teams(camp, season, r["date"]))
                 if z else False for r, z in zip(S.rows, late)]
        f["late"], f["minor"] = late * 1.0, np.array(minor) * 1.0
        lab = C.D1_CONFERENCES
        now, conf, seen = {t: p["conf"] for t, p in rt.load_prior(season).items()}, {"home": [], "away": []}, 0
        for i, r in enumerate(S.rows):  # a team's conference is the one in its last game before today, the prior's before its first
            while S.day[seen] < S.day[i]:
                for x in conf:
                    y = S.rows[seen]
                    now[y[x]] = lab.get(y[x + "_conf"], now.get(y[x], ""))
                seen += 1
            for x in conf:
                conf[x].append(now.get(r[x], ""))
        f["hc"], f["ac"] = (np.array(v) for v in conf.values())
        f["cg"] = f["hc"] == f["ac"]
        f["cgfit"] = f["cg"] & np.array([bool(r["conf_game"]) for r in S.rows])
        f["act"] = S.pace
    _STATIC[season] = f
    return f


def usable(R, season):
    old = True if load(season).has.any() else np.minimum(R["hg"], R["ag"]) >= 10  # no prior: wait for 10 games
    return R["ok"] & static(season)["fok"] & old


def frame(R, season):
    f, keep = static(season), usable(R, season)
    return {k: v[keep] for k, v in {**R, **f}.items()}


def stack(frames):
    return {k: np.concatenate([f[k] for f in frames]) for k in frames[0]}


def ols(X, y, ridge=0.0):
    return np.linalg.solve(X.T @ X + ridge * np.eye(X.shape[1]), X.T @ y)


def exp_f(R, off, f):
    dfn = "a" if off == "h" else "h"
    return R[f"{off}o_{f}"] + R[f"{dfn}d_{f}"] - R["l_" + f]


def paceX(R):
    lh, la = np.log(R["ht"] / R["lt"]), np.log(R["at"] / R["lt"])
    return np.column_stack([np.ones(len(lh)), lh, la, lh * la, np.abs(lh - la)])


def featsM(R, fl):
    """Margin features; for NCAAB also the luck-adjusted total."""
    po = R["ht"] * R["at"] / R["lt"]
    if NBA:
        hp, ap = points(R, po)
        return np.column_stack([hp - ap, R["ab"] - R["hb"], R["rest"]]), hp + ap
    lo = [fl * (R[f"{s}{x}_tp"] - R["l_tp"]) * R[f"{s}{x}_tpa"] * 300 * R[f"w{s}{x}"] for s in "ha" for x in "od"]
    hp, ap = points(R, po, lo)
    return np.column_stack([hp - ap] + [100 * (exp_f(R, "h", f) - exp_f(R, "a", f)) for f in edge.FF]), hp + ap


def featsT(R, tot, pace=None, conf=None):
    if NBA:
        level = 2 * R["le"] * R["lt"] / 100
        return np.column_stack([np.ones(len(tot)), tot - level, R["hb"] + R["ab"], R["po"]]), level
    php, pap = points(R, R["lt"] * np.exp(paceX(R) @ np.array(pace)))
    pt = php + pap
    tp = exp_f(R, "h", "tpar") + exp_f(R, "a", "tpar") - 2 * R["l_tpar"]
    ftr = exp_f(R, "h", "ftr") + exp_f(R, "a", "ftr") - 2 * R["l_ftr"]
    names, inv = np.unique(np.concatenate([R["hc"], R["ac"]]), return_inverse=True)
    val = np.array([conf.get(x, 0.0) for x in names])[inv]
    ch, ca = val[:len(tot)], val[len(tot):]
    X = [np.ones(len(tot)), pt, tot - pt, 100 * tp, 100 * (exp_f(R, "a", "tpar") - exp_f(R, "h", "tpar")), 100 * ftr,
         100 * (R["ho_ft"] + R["ao_ft"] - 2 * R["l_ft"]), np.where(R["cg"], ch, 0.25 * (ch + ca)), (R["sday"] < edge.EARLY_DAYS) * 1.0,
         (~R["v"]) * R["late"], R["minor"]]
    return np.column_stack(X), np.zeros(len(tot))


def fit(R, fl, only=None):
    q = R["sday"] >= FIT_DAY
    R = {k: v[q] for k, v in R.items()} if not q.all() else R
    M, tot = featsM(R, fl)
    ridge, P = (0.0 if NBA else 10.0), {"fl": fl}
    P["margin"] = ols(M, R["margin"], ridge)
    if only == "m":
        return P
    if not NBA:
        P["pace"] = ols(paceX(R), np.log(R["act"] / R["lt"]))
        hp, ap = points(R, R["ht"] * R["at"] / R["lt"])
        res = (R["total"] - hp - ap)[R["cgfit"]]
        names, inv = np.unique(R["hc"][R["cgfit"]], return_inverse=True)
        P["conf"] = dict(zip(names, np.bincount(inv, res) / (np.bincount(inv) + 300)))
    X, level = featsT(R, tot, P.get("pace"), P.get("conf"))
    P["total"] = ols(X, R["total"] - level, ridge)
    return P


def predict(R, P, total=True):
    """(margin, total) of one season's games, the NBA's recent-miss correction included."""
    M, tot = featsM(R, P["fl"])
    m = M @ np.array(P["margin"])
    if not total:
        return m, None
    X, level = featsT(R, tot, P.get("pace"), P.get("conf"))
    t = level + X @ np.array(P["total"])
    if NBA:
        days, inv = np.unique(R["day"], return_inverse=True)
        miss, cnt = np.bincount(inv, R["total"] - t), np.bincount(inv)
        for i, dd in enumerate(days):
            w = 0.5 ** ((dd - days[:i]) / edge.MISS_HALF_LIFE)
            t[inv == i] += (w * miss[:i]).sum() / ((w * cnt[:i]).sum() + edge.MISS_SHRINK)
    return m, t


def live_params():
    P = {"fl": 0.5, "margin": edge.PARAMS["margin"], "total": edge.PARAMS["total"]}
    return P if NBA else {**P, "pace": edge.PARAMS["pace"], "conf": edge.PARAMS["conf"]}


# --- running settings ----------------------------------------------------------------------------

_POOL, _MEMO = None, {}
RATE_KEYS = [k for k in LIVE if k != "fl"]


def _job(a):
    return frame(rate(*a), a[0])


def frames(K, seasons):
    """{season: rated games} under K; two worker processes, remembered (not the formula-only knob)."""
    global _POOL
    _POOL = _POOL or ProcessPoolExecutor(2)
    key = lambda s: (s, repr([K[k] for k in RATE_KEYS]))  # noqa: E731
    todo = sorted((s for s in seasons if key(s) not in _MEMO), key=lambda s: -s)
    for s, R in zip(todo, _POOL.map(_job, [(s, K) for s in todo])):
        _MEMO[key(s)] = R
    out = {s: _MEMO[key(s)] for s in seasons}
    while len(_MEMO) > 12 * len(EXPLORE):
        _MEMO.pop(next(iter(_MEMO)))
    return out


def cv(K):
    """Explore, each season projected by a formula fit on the others: {season: (margin errors^2, total errors^2, days)}."""
    F, out = frames(K, EXPLORE), {}
    for s in EXPLORE:
        P = fit(stack([F[y] for y in EXPLORE if y != s]), K["fl"])
        m, t = predict(F[s], P)
        out[s] = ((F[s]["margin"] - m) ** 2, (F[s]["total"] - t) ** 2, F[s]["day"])
    return out


def boot(diff, day, sims=2000):
    """Mean of diff with its 95% range, whole days resampled."""
    _, inv = np.unique(day, return_inverse=True)
    s, n = np.bincount(inv, diff), np.bincount(inv)
    pick = np.random.default_rng(1223).integers(0, len(n), (sims, len(n)))
    x = s[pick].sum(1) / n[pick].sum(1)
    return diff.mean(), *np.quantile(x, [0.025, 0.975])


def compare(E, B, k):
    if any(len(E[s][k]) != len(B[s][k]) for s in E):
        raise ValueError("a setting lost games: the solver did not settle")
    d = {s: E[s][k] - B[s][k] for s in E}
    pooled = boot(np.concatenate(list(d.values())), np.concatenate([E[s][2] for s in E]))
    return pooled, {s: v.mean() for s, v in d.items()}


def keeps(pooled, by):
    changed = [v for v in by.values() if abs(v) > 1e-9]
    return pooled[0] < 0 and sum(v < 0 for v in changed) > len(changed) / 2


def rng(b):
    return f"{b[0]:+.3f} [{b[1]:+.3f}, {b[2]:+.3f}]"


def step(name, grid, K, E, L, k=0, top=4, extend=None):
    """Try each {knob: value} of grid on top of K. k: 0 judges the margin, 1 the total. Returns the carried (K, errors)."""
    res = []
    for ch in grid:
        e = cv({**K, **ch})
        p, by = compare(e, E, k)
        res.append((p[0], ch, e, p, by))
    res.sort(key=lambda r: r[0])
    if extend and (more := extend(res[0][1])):
        for ch in more:
            e = cv({**K, **ch})
            p, by = compare(e, E, k)
            res.append((p[0], ch, e, p, by))
        res.sort(key=lambda r: r[0])
    what = ("margin", "total")
    print(f"\n{name}  ({len(res)} settings, judged on the {what[k]})")
    for _, ch, e, p, by in res[:top] + res[top:][-1:]:
        o = compare(e, E, 1 - k)[0]
        print(f"   {str(ch):<64} {what[k]} {rng(p)}  {what[1 - k]} {o[0]:+.3f}   " + " ".join(f"{s % 100}:{v:+.2f}" for s, v in by.items()))
    _, ch, e, p, by = res[0]
    if all(K[q] == v for q, v in ch.items()) or not keeps(p, by):
        print("   -> nothing kept", flush=True)
        return K, E
    alone = compare(cv({**LIVE, **ch}), L, k)[0]
    print(f"   -> KEPT {ch}; alone from live {rng(alone)}", flush=True)
    return {**K, **ch}, e


def explore():
    K, L = dict(LIVE), cv(LIVE)
    E, N0 = L, C.PRIOR_GAMES
    n = sum(len(v[0]) for v in L.values())
    print(f"{C.SPORT} explore {EXPLORE[0]}-{EXPLORE[-1]}, {n} games. Live settings, formula refit by season: margin squared error "
          f"{np.concatenate([v[0] for v in L.values()]).mean():.3f}, total {np.concatenate([v[1] for v in L.values()]).mean():.3f}. Changes below are per game.")
    halves = (None, 40, 20, 10) if NBA else (None, 20, 10, 5)
    sizes = (5, 10, 15, 20, 30) if NBA else (3, 5, 8, 12, 16)
    both = lambda s, h: {"no": s, "nd": s, "h": h}  # noqa: E731
    end = lambda v, grid: [v * 0.5] if v == min(grid) else [v * 1.5] if v == max(grid) else []  # noqa: E731
    hmore = lambda h: [h / 2] if h == halves[-1] else []  # noqa: E731

    def more(ch):
        s2, h2 = end(ch["no"], sizes), hmore(ch["h"])
        return [both(s, h) for s in (*sizes, *s2) for h in (*halves, *h2) if s in s2 or h in h2]
    K, E = step("1a prior size x fade", [both(s, h) for s in sizes for h in halves], K, E, L, extend=more)
    x = (0.5, 0.7, 1, 1.4, 2)
    K, E = step("1b prior size, offense x defense", [{"no": K["no"] * a, "nd": K["nd"] * b, "h": K["h"]} for a in x for b in x], K, E, L,
                extend=lambda ch: [{"no": a, "nd": b, "h": K["h"]} for a in [ch["no"], *end(ch["no"], [K["no"] * z for z in x])]
                                   for b in [ch["nd"], *end(ch["nd"], [K["nd"] * z for z in x])] if (a, b) != (ch["no"], ch["nd"])])
    ps = [N0 * a for a in (0.25, 0.5, 1, 1.5, 2.5)]

    def pmore(ch):
        s2, h2 = end(ch["nt"], ps), hmore(ch["ht"])
        return [{"nt": s, "ht": h} for s in (*ps, *s2) for h in (*halves, *h2) if s in s2 or h in h2]
    K, E = step("1c prior for pace", [{"nt": s, "ht": h} for s in ps for h in halves], K, E, L, k=1, extend=pmore)
    curves = [C.RECENCY, None, (60, 120, 0.6), (20, 60, 0.5), (10, 40, 0.4), 180, 90, 45]
    K, E = step("2a recency, offense and defense", [{"ro": c, "rd": c} for c in curves], K, E, L, extend=lambda ch: [{"ro": c, "rd": c} for c in (30, 20)] if ch["ro"] == 45 else [])
    cs = [K["ro"]] + [c for c in (None, 180, 90, 45) if c != K["ro"]]
    K, E = step("2b recency, offense x defense", [{"ro": a, "rd": b} for a in cs for b in cs], K, E, L)
    K, E = step("2c recency for pace", [{"rt": c} for c in curves + [20]], K, E, L, k=1, extend=lambda ch: [{"rt": c} for c in (10, 5)] if ch["rt"] == 20 else [])
    blow = [("raw", c, s) for c in (15, 20, 25) for s in (0.0, 0.5)] + [("surprise", c, s) for c in (10, 15, 20, 25) for s in (0.0, 0.5)]
    K, E = step("3 blowouts", [{"blow": b} for b in [None] + blow], K, E, L,
                extend=lambda ch: [{"blow": ("surprise", c, s)} for c in (30, 35, 40) for s in (0.0, 0.5)] if ch["blow"] and ch["blow"][:2] == ("surprise", 25) else [])
    q, fl = (0.0, 0.25, 0.5, 0.75), ((0.5,) if NBA else (0.0, 0.25, 0.5))
    K, E = step("4a 3-point luck", [{"a3": (a, b), "fl": f} for a in q for b in q for f in fl], K, E, L)
    K, E = step("4b free-throw luck", [{"aft": (a, b)} for a in (0.0, 0.25, 0.5) for b in (0.0, 0.5, 1.0)], K, E, L)
    K, E = step("4c 3-point target: own season", [{"a3": K["a3"], "k3": None, "fl": K["fl"]}] + [{"a3": (1.0, 1.0), "k3": z, "fl": f} for z in (10, 30, 80) for f in fl], K, E, L)
    K, E = step("5a strength of schedule", [{"gamma": g} for g in (0.7, 0.8, 0.9, 1.0, 1.1)], K, E, L)
    K, E = step("5b mismatches", [{"mis": g} for g in ((None, 10, 15, 20) if NBA else (None, 20, 30, 40))], K, E, L)
    K, E = step("6a home court", [{"hca": h} for h in ((.003, .004, .005, .006, .007) if NBA else (.008, .010, .011, .012, .013, .014))], K, E, L)
    K, E = step("6b home court follows the season", [{"hn": z} for z in (None, 300, 1000, 3000)], K, E, L)
    print("\n7 drop-one (change when a kept piece goes back to live; above zero = the piece earns its place)")
    pieces = {"prior": ("no", "nd", "h"), "prior pace": ("nt", "ht"), "recency": ("ro", "rd"), "recency pace": ("rt",), "blowouts": ("blow",),
              "3-point luck": ("a3", "k3", "fl"), "free throws": ("aft",), "schedule": ("gamma",), "mismatch": ("mis",), "home court": ("hca", "hn")}
    for name, ks in pieces.items():
        if all(K[k] == LIVE[k] for k in ks):
            continue
        j = 1 if "pace" in name else 0
        K2 = {**K, **{k: LIVE[k] for k in ks}}
        e = cv(K2)
        p = compare(e, E, j)[0]
        print(f"   without {name:<14} {'total' if j else 'margin'} {rng(p)}" + ("  -> dropped" if p[0] < 0 else ""), flush=True)
        if p[0] < 0:
            K, E = K2, e
    changed = {k: v for k, v in K.items() if v != LIVE[k]}
    print(f"\nCARRIED: {changed or 'nothing; the live settings stay'}")
    for j, w in enumerate(("margin", "total")):
        p, by = compare(E, L, j)
        print(f"   explore {w:<7}{rng(p)}  " + " ".join(f"{s}:{v:+.2f}" for s, v in by.items()))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rating_weights.json").write_text(json.dumps(changed))


# --- grading the carried combination ---------------------------------------------------------------

def carried():
    ch = json.loads((OUT / "rating_weights.json").read_text())
    return {**LIVE, **{k: tuple(v) if isinstance(v, list) else v for k, v in ch.items()}}, ch


def line_arrays(season):
    """{name: (margin line, total line)} per game, nan where there is no usable line."""
    rows, nan = load(season).rows, float("nan")
    if NBA:
        from lab.backtest import close_ok, open_ok
        ot, mk = (lambda r: "open_total" not in (r["line_flag"] or "")), (lambda r: True)
    else:
        from lab.lines import close_ok, open_ok, open_total_ok as ot
        mk = lambda r: r["book"] in ("DraftKings", "consensus")  # noqa: E731
    val = lambda r, k, ok, sg=1: sg * r[k] if r[k] is not None and mk(r) and ok(r) else nan  # noqa: E731
    return {"open": (np.array([val(r, "open_spread", open_ok, -1) for r in rows]), np.array([val(r, "open_total", ot) for r in rows])),
            "close": (np.array([val(r, "close_spread", close_ok, -1) for r in rows]), np.array([val(r, "close_total", lambda r: True) for r in rows]))}


def share(x, y):
    q = ~np.isnan(x + y)
    x, y = x[q] - x[q].mean(), y[q] - y[q].mean()
    if len(x) < 30:
        return "n<30"
    b = (x @ y) / (x @ x)
    se = math.sqrt(((y - b * x) ** 2).sum() / (len(x) - 2) / (x @ x))
    return f"{b:+.3f} [{b - 1.96 * se:+.3f}, {b + 1.96 * se:+.3f}] n={len(x)}"


def grade(seasons, K, models, show_lines):
    """models: {label: (settings, formula)}; the first is the baseline."""
    data = {}
    for name, (k, P) in models.items():
        F = frames(k, seasons)
        for s in seasons:
            data[name, s] = (F[s], *predict(F[s], P))
    names = list(models)
    base = names[0]
    cat = lambda n, f: np.concatenate([f(*data[n, s]) for s in seasons])  # noqa: E731
    day, sday, seas = (cat(base, lambda R, m, t, z=z: R[z]) for z in ("day", "sday", "season"))
    parts = [("all", day > 0)] + [(str(s), seas == s) for s in seasons] + [("first 60 days", sday < 60), ("days 60-119", (sday >= 60) & (sday < 120)), ("day 120 on", sday >= 120)]
    parts += [(f"{s} first 60 days", (seas == s) & (sday < 60)) for s in seasons]
    for j, w in ((1, "margin"), (2, "total")):
        err = {n: cat(n, lambda R, m, t: (R[w] - (m if j == 1 else t)) ** 2) for n in names}
        raw = {n: cat(n, lambda R, m, t: R[w] - (m if j == 1 else t)) for n in names}
        for n in names[1:]:
            print(f"\n{w}: {n} against {base}")
            for label, q in parts:
                if q.sum():
                    print(f"   {label:<20}{q.sum():>6} games  {err[base][q].mean():8.2f} -> {err[n][q].mean():8.2f}   {rng(boot((err[n] - err[base])[q], day[q]))}"
                          f"   average miss {np.abs(raw[base][q]).mean():.3f} -> {np.abs(raw[n][q]).mean():.3f}")
    if show_lines:
        print("\nGap share: how much of the projection's gap from the line shows up in the result (0 = the line knew it all)")
        for label, ss, which in show_lines:
            for w, i in (("margin", 0), ("total", 1)):
                ln = np.concatenate([line_arrays(s)[which][i][(rate_ok(s, models[base][0]))] for s in ss])
                y = np.concatenate([data[base, s][0][w] for s in ss])
                for n in names:
                    p = np.concatenate([data[n, s][1 + i] for s in ss])
                    print(f"   {label:<26}{w:<7} {n:<28} {share(p - ln, y - ln)}")


def rate_ok(season, K):
    """Which of the season's games the frame keeps (the same for every setting)."""
    key = ("ok", season)
    if key not in _MEMO:
        _MEMO[key] = usable(rate(season, LIVE), season)
    return _MEMO[key]


def holdout():
    K, ch = carried()
    print(f"{C.SPORT}: carried combination {ch}")
    if not ch:
        return print("Nothing was carried: 2024-2027 not opened.")
    P0 = fit(stack(list(frames(LIVE, EXPLORE).values())), LIVE["fl"])
    P1 = fit(stack(list(frames(K, EXPLORE).values())), K["fl"])
    show = lambda P: {k: (v if k == "fl" else [round(float(x), 4) for x in v]) for k, v in P.items() if k != "conf"}  # noqa: E731
    print("formula, live settings refit on explore:", show(P0), "\nformula, new settings:", show(P1))
    models = {"live": (LIVE, live_params()), "new": (K, P1), "live settings, formula refit": (LIVE, P0)}
    grade(HOLDOUT, K, models, [("DraftKings open 2026-27", (2026, 2027), "open"), ("DraftKings close 2026-27", (2026, 2027), "close")])
    print("\nnew against the live settings with the formula refit (the fair pair)")
    grade(HOLDOUT, K, {"live refit": (LIVE, P0), "new": (K, P1)}, None)
    print("\nExplore lines (formula fit on the same seasons)")
    F0, F1 = frames(LIVE, EXPLORE), frames(K, EXPLORE)
    for w, i in (("margin", 0), ("total", 1)):
        ln = np.concatenate([line_arrays(s)["close"][i][rate_ok(s, LIVE)] for s in EXPLORE])
        for n, F, P in (("live", F0, P0), ("new", F1, P1)):
            p, y = np.concatenate([predict(F[s], P)[i] for s in EXPLORE]), np.concatenate([F[s][w] for s in EXPLORE])
            print(f"   consensus close to 2023  {w:<7} {n:<6} {share(p - ln, y - ln)}")


# --- does the harness equal the live code? -----------------------------------------------------------

def check():
    seasons = EXPLORE if NBA else list(range(2016, 2027))
    F = {s: frame(rate(s, LIVE), s) for s in seasons + [2027]}
    P = fit(stack([F[s] for s in seasons]), 0.5)
    print(f"formula refit on {seasons[0]}-{seasons[-1]} against the live one ({sum(len(F[s]['day']) for s in seasons)} games)")
    for k in ("margin", "total") + (() if NBA else ("pace",)):
        print(f"   {k:<7} refit {[round(float(x), 4) for x in P[k]]}\n           live  {list(edge.PARAMS[k])}")
    if not NBA:
        print(f"   conference table: largest difference {max(abs(P['conf'].get(c, 0) - v) for c, v in edge.PARAMS['conf'].items()):.3f}")
    worst = [0.0, 0.0]
    n = 0
    for s in (EXPLORE[1], 2027):
        S, R = load(s), F[s]
        ok = usable(rate(s, LIVE), s)
        m, t = predict(R, live_params())
        pos = {S.rows[i]["game_id"]: j for j, i in enumerate(np.flatnonzero(ok))}
        days = sorted({r["date"] for r in S.rows})
        prior = rt.load_prior(s)
        for day in days[3::max(1, len(days) // 12)]:
            prof = rt.compute(S.rows, date.fromisoformat(day), prior)
            keys = rt.Rating.__dataclass_fields__
            T = {q: rt.Rating(**{k: p[k] for k in keys}) for q, p in prof.items()}
            lg = rt.league(T)
            if NBA:
                last, miss = edge.last_played(S.rows, day), edge.recent_miss(S.rows, s, day)
            else:
                fac, lgf = edge.team_factors(S.rows, day)
                camp = edge.minor_post_teams(S.rows, s, day)
            for r in (x for x in S.rows if x["date"] == day and x["game_id"] in pos):
                h, a = T[r["home"]], T[r["away"]]
                if NBA:
                    p = edge.project(h, a, lg, r["neutral"], edge.rest_from(last, h.team, day), edge.rest_from(last, a.team, day), r["season_type"] == 3, miss)
                else:
                    p = edge.project(h, a, lg, r["neutral"], fac.get(h.team) or edge.league_team(lgf), fac.get(a.team) or edge.league_team(lgf), lgf,
                                     edge.season_day(S.rows, day), h.conf == a.conf, late=edge.is_late(day),
                                     minor_post=edge.minor_postseason(s, day, h.team, a.team, r["neutral"], camp))
                j = pos[r["game_id"]]
                worst = [max(worst[0], abs(p[0] - m[j])), max(worst[1], abs(p[1] - t[j]))]
                n += 1
    print(f"live code against this harness, {n} games on spread days of {EXPLORE[1]} and 2027: largest difference margin {worst[0]:.3f}, total {worst[1]:.3f} points")


if __name__ == "__main__":
    {"check": check, "explore": explore, "holdout": holdout}[(sys.argv[1:] or ["check"])[0]]()
