"""Does a team's past say more than last season's rating? Test H, pre-registered in lab/IDEAS.md (2026-12-23).

PLAN, written before any run. Anything not in this list is labelled "made after the first run" in the write-up.

Baseline  The live prior: last season's data-only final rating (offense, defense, pace), 30% to average, 5 games.
Target    Each team's data-only final AdjO, AdjD and pace that season, against that season's average team.
          Offense, defense and pace are three separate fits, so each gets its own weights.
Fit       Season S uses seasons before S only (2015 is the first with games, so 2018 learns from 2016 and 2017).
          Least squares on last season's rating; every added item is first stripped of what last season's rating
          already says about it (a regression on the same earlier seasons), so a missing item means "nothing new"
          and counts 0. Added items carry a fixed ridge penalty (50 rows). An item with under 100 earlier
          team-seasons is left out for that season. A team-season with under 10 games counts as missing.
Groups    One at a time, in this order. O/D/pace use their own column unless it says otherwise.
          1 own      last season's rating with fitted weights (offense and defense each see both; pace sees pace)
          2 older    ratings two, three and four years back
          3 finish   rank (share of teams below) and win share last season (O, D)
          4 trend    slope over the last four seasons, three or more known (O, D: net rating; pace: pace)
          5 late     last 10 games, adjusted for opponent and home court, against the whole season
          6 post     made the NCAA tournament, and wins in it (O, D; 2020 had none = missing). The field is read
                     from the log: neutral games after Selection Sunday linked to the season's last game
          7 program  mean of every season known since 2015, three or more
          8 conf     last season's mean rating of the other members of the COMING season's conference
          9 absent   teams with no last season: the latest earlier season stands in for it, and a newcomer to
                     Division I starts at the average first season of earlier newcomers (two or more known);
                     the live prior gives both nothing. Graded only on games the baseline also projects.
          Then the prior's worth in games: 3, 4, 5, 6, 7, 8, 10.
Keep rule A group stays if, on explore (2018-2023, all games), the margin's squared error with it is lower than
          without it, pooled AND in 4 or more of the 6 seasons. The games setting is the lowest pooled error.
          "own" is tested against the live prior; each later group against what has been kept so far.
Step one  (information only, never used to choose) error in predicting the final rating, explore seasons.
Step two  The live solver and edge formulas (quant.model.edge, live coefficients, no slate scale) walk forward:
          a game sees only games before its day. Opening day has no factors, so it uses the efficiency model, as live.
Holdout   2024-2027, once, for the one combination chosen. 95% ranges resample whole days.
Pass      All of: margin squared error lower over all games; lower in 3 or more of 4 seasons; the range for the first
          60 days (season_day < 60) wholly below zero in each of the 4 seasons; the total's range not wholly above
          zero. The four seasons' first 60 days pooled is shown beside it, but the verdict uses each season.
Checks    (never used to choose) Gap share: slope of (result - line) on (model - line), consensus close 2018-2023,
          DraftKings open and close 2026-2027, and in the first 60 days; and the slope of (result - line) on
          (new - old). Scale: both arms multiplied by the best slope from earlier seasons (days 0-29, 30-59, 60+),
          to see whether a gain is knowledge or only spread.
Not here  Coaches, transfers, recruits and returning minutes: ESPN's log has none of them, and nothing stands in.

    python -m lab.studies.team_history check     # the fast solver against rt.compute and edge.project
    python -m lab.studies.team_history explore   # step one, the groups, the games grid
    python -m lab.studies.team_history holdout   # once
    python -m lab.studies.team_history now       # the 2027 prior and today's ratings, old and new
"""
import math
import os
import pickle
import sys
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # small arrays: threads only slow it down

import numpy as np

from lab import lines
from quant import config as C
from quant.data import gamelog, ratings as rt
from quant.model import edge

OUT = Path(__file__).resolve().parents[1] / "out" / "team_history"
FIRST = 2015
EXPLORE, HOLDOUT = range(2018, 2024), range(2024, 2028)
CONSENSUS, DK = range(2018, 2024), (2026, 2027)
GAMES_GRID = (3, 4, 5, 6, 7, 8, 10)
RIDGE, MIN_ROWS, MIN_GAMES, LATE_GAMES = 50.0, 100, 10, 10
GROUPS = ("own", "older", "finish", "trend", "late", "post", "program", "conf", "absent")
EARLY = 60
COMP = "ODT"  # offense, defense (points saved, so more is better), pace

# --- the game log as arrays, and the live solver in numpy ----------------------------------------


@lru_cache(None)
def season(s: int) -> dict:
    """One season's games as arrays. Team indexes follow `teams`: this season's teams, then last season's others."""
    rows = [lines.clean(r) for r in gamelog.load(s)]
    here = {r[k] for r in rows for k in ("home", "away")}
    last = {r[k] for r in gamelog.load(s - 1) for k in ("home", "away")}
    teams = sorted(here) + sorted(last - here)
    ix = {t: i for i, t in enumerate(teams)}
    col = lambda f, t=float: np.array([f(r) for r in rows], t)  # noqa: E731
    poss = col(lambda r: (rt.possessions(r, "h") + rt.possessions(r, "a")) / 2)
    day = col(lambda r: date.fromisoformat(r["date"]).toordinal(), int)
    d = {"season": s, "rows": rows, "teams": teams, "ix": ix, "here": here, "n": len(rows), "day": day, "poss": poss,
         "pace": poss * 40 / (40 + 5 * (col(lambda r: r["periods"]) - 2)), "neutral": col(lambda r: r["neutral"], bool),
         "h": col(lambda r: ix[r["home"]], int), "a": col(lambda r: ix[r["away"]], int),
         "hp": col(lambda r: r["h_pts"]), "ap": col(lambda r: r["a_pts"]), "sday": day - day[0]}
    label = lambda r, k: C.D1_CONFERENCES.get(r[k], "")  # noqa: E731
    d["conf"] = {r[side]: label(r, f"{side}_conf") for r in rows for side in ("home", "away")}
    return d


def _obs(d: dict) -> dict:
    """Two rows per game (each team's view), home court removed, in game order."""
    if "obs" not in d:
        k, v = C.HCA_EFF, np.where(d["neutral"], 0, 1)
        pair = lambda x, y: np.column_stack([x, y]).ravel()  # noqa: E731
        hf = lambda s: (1 + k * s) ** 2  # noqa: E731
        oe_h, oe_a = 100 * d["hp"] / d["poss"], 100 * d["ap"] / d["poss"]
        d["obs"] = {"i": pair(d["h"], d["a"]), "j": pair(d["a"], d["h"]), "o": pair(oe_h / hf(v), oe_a / hf(-v)),
                    "d": pair(oe_a / hf(-v), oe_h / hf(v)), "t": pair(d["pace"], d["pace"]), "day": pair(d["day"], d["day"])}
    return d["obs"]


def solve(d: dict, asof: int, prior=None, has=None, worth: float = 0.0, warm=None, tol: float = 1e-5):
    """Every team's (AdjO, AdjD, pace) from games before `asof`: rt._solve on arrays.

    prior: teams x 3 raw ratings, has: which teams have one. Returns (ratings, rated mask, games)."""
    ob, N = _obs(d), len(d["teams"])
    m = int(np.searchsorted(ob["day"], asof))
    g = int(np.searchsorted(d["day"], asof))
    w0 = np.where(has, worth, 0.0) if has is not None else np.zeros(N)
    P = np.where(has[:, None], prior, 0.0) if has is not None else np.zeros((N, 3))
    if m:
        lg_e = 100 * (d["hp"][:g].sum() + d["ap"][:g].sum()) / (2 * d["poss"][:g].sum())
        lg_t = d["pace"][:g].mean()
    else:
        lg_e, lg_t = P[has, 0].mean(), P[has, 2].mean()
    i, j = ob["i"][:m], ob["j"][:m]
    full, end, floor = C.RECENCY
    w = np.clip(1 - (1 - floor) * (asof - ob["day"][:m] - full) / (end - full), floor, 1.0)
    n = np.bincount(i, minlength=N)
    sw = w0 + np.bincount(i, w, N)
    on = sw > 0
    sw = np.where(on, sw, 1.0)
    ao, ad, at = w * ob["o"][:m] * lg_e, w * ob["d"][:m] * lg_e, w * ob["t"][:m] * lg_t
    x = np.array([lg_e, lg_e, lg_t]) * np.ones((N, 1)) if warm is None else warm.copy()
    if warm is None and has is not None:
        x[has] = P[has]
    o, dd, t = x.T.copy()
    base = (w0[:, None] * P).T
    for _ in range(rt.SOLVE_MAX):
        no = np.sqrt(o * (base[0] + np.bincount(i, ao / dd[j], N)) / sw)
        nd = np.sqrt(dd * (base[1] + np.bincount(i, ad / o[j], N)) / sw)
        nt = np.sqrt(t * (base[2] + np.bincount(i, at / t[j], N)) / sw)
        no, nd, nt = np.where(on, no, o), np.where(on, nd, dd), np.where(on, nt, t)
        if has is None:
            c = math.sqrt(nd[on].sum() / no[on].sum())
            no, nd = np.where(on, no * c, no), np.where(on, nd / c, nd)
        moved = max(np.abs(no - o).max(), np.abs(nd - dd).max(), np.abs(nt - t).max())
        o, dd, t = no, nd, nt
        if moved < tol:
            break
    return np.column_stack([o, dd, t]), on, n


@lru_cache(None)
def final(s: int) -> dict:
    """The data-only final of season s: raw ratings, the season's facts about each team, all keyed by team."""
    d = season(s)
    if not d["n"] or s < FIRST:
        return {}
    end = (gamelog.season_days(s)[1] + timedelta(days=1)).toordinal()
    R, on, n = solve(d, end)
    lo, lt = R[on, 0].mean(), R[on, 2].mean()
    X = np.column_stack([R[:, 0] - lo, lo - R[:, 1], R[:, 2] - lt])  # against the average team, more = better
    net = X[:, 0] + X[:, 1]
    order = np.argsort(np.argsort(np.where(on, net, -99)))[: len(net)]
    share = (order - (~on).sum()) / max(on.sum() - 1, 1)
    won, played = np.zeros(len(net)), np.zeros(len(net))
    hw = d["hp"] > d["ap"]
    np.add.at(won, d["h"], hw)
    np.add.at(won, d["a"], ~hw)
    np.add.at(played, d["h"], 1)
    np.add.at(played, d["a"], 1)
    ob = _obs(d)
    lg_e, lg_t = 100 * (d["hp"] + d["ap"]).sum() / (2 * d["poss"].sum()), d["pace"].mean()
    adj = np.column_stack([ob["o"] * lg_e / R[ob["j"], 1], -ob["d"] * lg_e / R[ob["j"], 0], ob["t"] * lg_t / R[ob["j"], 2]])
    adj -= np.column_stack([R[ob["i"], 0], -R[ob["i"], 1], R[ob["i"], 2]])
    late = {}
    for t in np.flatnonzero(on):
        late[t] = adj[np.flatnonzero(ob["i"] == t)[-LATE_GAMES:]].mean(0)
    field = ncaa(s)
    return {"lo": lo, "lt": lt, "teams": {
        d["teams"][i]: {"r": X[i], "net": net[i], "games": int(n[i]), "rank": share[i], "win": won[i] / played[i],
                        "late": late[i], "conf": d["conf"].get(d["teams"][i], ""),
                        "post": None if field is None else field.get(d["teams"][i], (0, 0))} for i in np.flatnonzero(on)}}


def ncaa(s: int) -> dict | None:
    """{team: (1, wins)} for the NCAA field: neutral games after Selection Sunday linked to the season's last game."""
    rows = [r for r in season(s)["rows"] if r["date"] > edge.selection_sunday(s) and r["neutral"]]
    if not rows or rows[-1]["date"] < f"{s}-04-01":
        return None
    field = {rows[-1]["home"], rows[-1]["away"]}
    while True:
        more = {t for r in rows if r["home"] in field or r["away"] in field for t in (r["home"], r["away"])}
        if more == field:
            break
        field = more
    wins = defaultdict(int)
    for r in rows:
        if r["home"] in field:
            wins[r["home"] if r["h_pts"] > r["a_pts"] else r["away"]] += 1
    return {t: (1, wins[t]) for t in field}


# --- the prior: what a team's past says about season S --------------------------------------------

def known(s: int, team: str) -> dict | None:
    f = final(s).get("teams", {}).get(team) if s >= FIRST else None
    return f if f and f["games"] >= MIN_GAMES else None


def _slope(vals: list) -> float | None:
    """Least-squares change per season; vals = [last season, two back, ...], None where unknown."""
    p = [(-k, v) for k, v in enumerate(vals) if v is not None]
    if len(p) < 3:
        return None
    x, y = np.array(p, float).T
    return float(((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum())


@lru_cache(None)
def items(s: int) -> dict:
    """{team: {group: 3 lists (O, D, pace) of values, None = unknown}} for teams known last season, entering season s."""
    conf, last = season(s)["conf"], final(s - 1)["teams"]
    members = defaultdict(list)
    for t, c in conf.items():
        if c and known(s - 1, t):
            members[c].append(t)
    out = {}
    for t in last:
        now = known(s - 1, t)
        if not now:
            continue
        back = [known(s - k, t) for k in range(1, 5)]
        past = [k for k in (known(y, t) for y in range(FIRST, s)) if k]
        g = {k: [[], [], []] for k in GROUPS}
        net = _slope([b and b["net"] for b in back])
        pace = _slope([b and b["r"][2] for b in back])
        mates = [x for x in members.get(conf.get(t, ""), ()) if x != t]
        for c in range(3):
            g["older"][c] = [b and b["r"][c] for b in back[1:]]
            g["trend"][c] = [net if c < 2 else pace]
            g["late"][c] = [now["late"][c]]
            g["program"][c] = [float(np.mean([p["r"][c] for p in past])) if len(past) >= 3 else None]
            g["conf"][c] = [float(np.mean([last[x]["r"][c] for x in mates])) if len(mates) >= 3 else None]
            if c < 2:
                g["finish"][c] = [now["rank"], now["win"]]
                g["post"][c] = list(now["post"]) if now["post"] else [None, None]
        out[t] = g
    return out


def base_cols(r, c: int) -> list:
    return [r[0], r[1]] if c < 2 else [r[2]]


@lru_cache(None)
def fit(s: int, groups: tuple) -> list[dict]:
    """One model per column, learned from the team-seasons before s."""
    out = []
    for c in range(3):
        B, F, y = [], [], []
        for q in range(FIRST + 1, s):
            it = items(q)
            for t, g in it.items():
                end = known(q, t)
                if end:
                    B.append(base_cols(known(q - 1, t)["r"], c))
                    F.append([v for k in groups if k in g for v in g[k][c]])
                    y.append(end["r"][c])
        B, y = np.array(B, float), np.array(y)
        F = np.array([[np.nan if v is None else v for v in f] for f in F], float).reshape(len(B), -1)
        strip, keep, Z = [], [], []
        for k in range(F.shape[1]):
            ok = ~np.isnan(F[:, k])
            if ok.sum() < MIN_ROWS or np.nanstd(F[:, k]) == 0:
                strip.append(None)
                continue
            A = np.column_stack([np.ones(ok.sum()), B[ok]])
            q = np.linalg.lstsq(A, F[ok, k], rcond=None)[0]
            z = np.where(ok, F[:, k] - q[0] - B @ q[1:], 0.0)
            sd = z[ok].std()
            strip.append((q, sd))
            keep.append(k)
            Z.append(z / sd)
        X = np.column_stack([B, *Z]) if Z else B
        pen = np.diag([1e-9] * B.shape[1] + [RIDGE] * len(Z))
        out.append({"beta": np.linalg.solve(X.T @ X + pen, X.T @ y), "strip": strip, "nb": B.shape[1], "n": len(y)})
    return out


def predict(s: int, groups: tuple) -> dict[str, np.ndarray]:
    """{team: (O, D, pace) against average} for season s. groups () = the live prior."""
    last = final(s - 1)["teams"]
    live = {t: (1 - C.PRIOR_REGRESS) * f["r"] for t, f in last.items()}
    if not groups:
        return live
    model, it, out = fit(s, groups), items(s), dict(live)

    def one(r, g):
        v = np.zeros(3)
        for c, m in enumerate(model):
            b = np.array(base_cols(r, c))
            v[c] = m["beta"][:m["nb"]] @ b
            vals = [x for k in groups if g and k in g for x in g[k][c]]
            j = m["nb"]
            for k, st in enumerate(m["strip"]):
                if st is None:
                    continue
                if g and vals[k] is not None:
                    v[c] += m["beta"][j] * (vals[k] - st[0][0] - b @ st[0][1:]) / st[1]
                j += 1
        return v
    for t in it:
        out[t] = one(last[t]["r"], it[t])
    if "absent" in groups:
        first = newcomers(s)
        for t in season(s)["here"] - set(it):
            old = next((k for k in (known(s - b, t) for b in range(2, 5)) if k), None)
            if old:
                out[t] = one(old["r"], None)
            elif not any(known(y, t) for y in range(FIRST, s)) and len(first) >= 2:
                out[t] = np.mean(first, axis=0)
    return out


def newcomers(s: int) -> list:
    """First full seasons, before s, of teams the log had not seen for 10+ games (2015's teams don't count)."""
    out = []
    for y in range(FIRST + 1, s):
        for t in final(y)["teams"]:
            if known(y, t) and not any(known(q, t) for q in range(FIRST, y)):
                out.append(final(y)["teams"][t]["r"])
    return out


def raw_prior(s: int, pred: dict) -> tuple[np.ndarray, np.ndarray]:
    """Predictions back to raw ratings around last season's averages, as make_prior does."""
    d, f = season(s), final(s - 1)
    P, has = np.zeros((len(d["teams"]), 3)), np.zeros(len(d["teams"]), bool)
    for t, v in pred.items():
        if t in d["ix"]:
            P[d["ix"][t]], has[d["ix"][t]] = (f["lo"] + v[0], f["lo"] - v[1], f["lt"] + v[2]), True
    return P, has


# --- the live projection on arrays ----------------------------------------------------------------

@lru_cache(None)
def factors(s: int) -> dict:
    """Each game's factor inputs as of its morning (they don't depend on the prior)."""
    OUT.mkdir(parents=True, exist_ok=True)
    p = gamelog.path(s).stat()
    cache = OUT / f"factors-{s}-{p.st_size}.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    from lab.studies import model_edge as ME
    ME.OUT = OUT / "raw"  # its own folder: other studies share the default one
    d, raw = season(s), ME.season_factors(s)
    n = d["n"]
    out = {f"{side}_{od}_{f}": np.zeros(n) for side in "ha" for od in "od" for f in edge.FACTORS}
    out |= {f"{side}_{k}": np.zeros(n) for side in "ha" for k in ("tpa_o_pp", "tpa_d_pp", "g")}
    out |= {f"lg_{f}": np.zeros(n) for f in edge.FACTORS}
    out["ok"] = np.zeros(n, bool)
    camp = [r for r in d["rows"] if r["date"] > edge.selection_sunday(s) and not r["neutral"]]
    out["late"] = np.array([edge.is_late(r["date"]) for r in d["rows"]])
    out["minor"] = np.array([late and edge.minor_postseason(s, r["date"], r["home"], r["away"], r["neutral"],
                                                            edge.minor_post_teams(camp, s, r["date"]))
                             for r, late in zip(d["rows"], out["late"])], bool)
    for i, r in enumerate(d["rows"]):
        day = raw["days"].get(r["date"])
        if not day:
            continue
        out["ok"][i] = True
        for f in edge.FACTORS:
            out[f"lg_{f}"][i] = day["lg"][f]
        for side, team in (("h", r["home"]), ("a", r["away"])):
            k = raw["teams"][team]
            for f in edge.FACTORS:
                out[f"{side}_o_{f}"][i], out[f"{side}_d_{f}"][i] = day["o"][f][k], day["d"][f][k]
            out[f"{side}_tpa_o_pp"][i], out[f"{side}_tpa_d_pp"][i] = day["tpa_o_pp"][k], day["tpa_d_pp"][k]
            out[f"{side}_g"][i] = day["g"][k]
    cache.write_bytes(pickle.dumps(out))
    return out


def project(s: int, H, A, lg_e, lg_t, worth: float) -> tuple[np.ndarray, np.ndarray]:
    """edge.project for every game of a season at once (H, A: games x 3 raw ratings)."""
    d, f, P, k = season(s), factors(s), edge.PARAMS, C.HCA_EFF
    kk = np.where(d["neutral"], 0.0, k)

    def pts(oh, dh, oa, da, poss):
        return oh * (1 + kk) * da * (1 + kk) / lg_e * poss / 100, oa * (1 - kk) * dh * (1 - kk) / lg_e * poss / 100
    poss = H[:, 2] * A[:, 2] / lg_t
    hp, ap = pts(H[:, 0], H[:, 1], A[:, 0], A[:, 1], poss)
    eff_m, eff_t = hp - ap, hp + ap
    ld, lo = P["luck"]
    lk = {(x, y): (f[f"{x}_{y}_tp"] - f["lg_tp"]) * f[f"{x}_tpa_{y}_pp"] * 300 * f[f"{x}_g"] / (f[f"{x}_g"] + worth)
          * (lo if y == "o" else ld) for x in "ha" for y in "od"}
    hp, ap = pts(H[:, 0] - lk["h", "o"], H[:, 1] - lk["h", "d"], A[:, 0] - lk["a", "o"], A[:, 1] - lk["a", "d"], poss)
    luck_m, luck_t = hp - ap, hp + ap
    ex = lambda x, y, q: f[f"{x}_o_{q}"] + f[f"{y}_d_{q}"] - f[f"lg_{q}"]  # noqa: E731
    M = [luck_m] + [100 * (ex("h", "a", q) - ex("a", "h", q)) for q in edge.FF]
    lh, la = np.log(H[:, 2] / lg_t), np.log(A[:, 2] / lg_t)
    b = P["pace"]
    ph = lg_t * np.exp(b[0] + b[1] * lh + b[2] * la + b[3] * lh * la + b[4] * np.abs(lh - la))
    hp, ap = pts(H[:, 0], H[:, 1], A[:, 0], A[:, 1], ph)
    pace_t = hp + ap
    ch = np.array([P["conf"].get(d["conf"][r["home"]], 0.0) for r in d["rows"]])
    ca = np.array([P["conf"].get(d["conf"][r["away"]], 0.0) for r in d["rows"]])
    same = np.array([d["conf"][r["home"]] == d["conf"][r["away"]] for r in d["rows"]])
    T = [np.ones(d["n"]), pace_t, luck_t - pace_t, 100 * (ex("h", "a", "tpar") + ex("a", "h", "tpar") - 2 * f["lg_tpar"]),
         100 * (ex("a", "h", "tpar") - ex("h", "a", "tpar")), 100 * (ex("h", "a", "ftr") + ex("a", "h", "ftr") - 2 * f["lg_ftr"]),
         100 * (f["h_o_ft"] + f["a_o_ft"] - 2 * f["lg_ft"]), np.where(same, ch, 0.25 * (ch + ca)),
         d["sday"] < edge.EARLY_DAYS, d["neutral"] & f["late"], f["minor"]]
    m = sum(x * y for x, y in zip(P["margin"], M))
    t = sum(x * y for x, y in zip(P["total"], T))
    return np.where(f["ok"], m, eff_m), np.where(f["ok"], t, eff_t)


_RUNS: dict = {}


def walk(s: int, groups: tuple, worth: float) -> dict:
    """Season s projected morning by morning: {"m", "t": arrays, NaN where a team had no rating yet}."""
    key = (s, groups, worth)
    if key not in _RUNS:
        d = season(s)
        P, has = raw_prior(s, predict(s, groups))
        H, A = np.full((d["n"], 3), np.nan), np.full((d["n"], 3), np.nan)
        E, T, warm = np.zeros(d["n"]), np.zeros(d["n"]), None
        for day in np.unique(d["day"]):
            R, on, _ = solve(d, int(day), P, has, worth, warm)
            warm = np.where(on[:, None], R, np.array([R[on, 0].mean(), R[on, 1].mean(), R[on, 2].mean()]))
            k = np.flatnonzero(d["day"] == day)
            X = np.where(on[:, None], R, np.nan)
            H[k], A[k] = X[d["h"][k]], X[d["a"][k]]
            E[k], T[k] = R[on, 0].mean(), R[on, 2].mean()
        m, t = project(s, H, A, E, T, worth)
        _RUNS[key] = {"m": m, "t": t, "H": H, "A": A, "E": E, "T": T}
    return _RUNS[key]


# --- grading --------------------------------------------------------------------------------------

LIVE = ((), C.PRIOR_GAMES)


def games(seasons, arm, base=LIVE) -> dict[str, np.ndarray]:
    """Both arms' errors on every game both project."""
    parts = []
    for s in seasons:
        d, a, b = season(s), walk(s, *base), walk(s, *arm)
        ok = ~np.isnan(a["m"]) & ~np.isnan(b["m"])
        M, T = d["hp"] - d["ap"], d["hp"] + d["ap"]
        parts.append({"season": np.full(ok.sum(), s), "day": d["day"][ok], "sday": d["sday"][ok], "margin": M[ok], "total": T[ok],
                      "m0": a["m"][ok], "m1": b["m"][ok], "t0": a["t"][ok], "t1": b["t"][ok],
                      "row": np.array([(s, i) for i in np.flatnonzero(ok)])})
    G = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    G["dm"] = (G["margin"] - G["m1"]) ** 2 - (G["margin"] - G["m0"]) ** 2
    G["dt"] = (G["total"] - G["t1"]) ** 2 - (G["total"] - G["t0"]) ** 2
    return G


def boot(v, day, sims: int = 4000) -> tuple[float, float, float]:
    """Mean and 95% range, whole days resampled."""
    _, ix = np.unique(day, return_inverse=True)
    S, N = np.bincount(ix, v), np.bincount(ix)
    pick = np.random.default_rng(1223).integers(0, len(S), (sims, len(S)))
    x = S[pick].sum(1) / N[pick].sum(1)
    return float(v.mean()), float(np.quantile(x, .025)), float(np.quantile(x, .975))


def rng(t) -> str:
    return f"{t[0]:+6.2f} [{t[1]:+6.2f},{t[2]:+6.2f}]"


def name(groups) -> str:
    return " + ".join(groups) or "live prior"


def step_one(s: int, groups: tuple) -> np.ndarray:
    """Errors predicting season s's final (O, D, pace, net), teams known both seasons."""
    p = predict(s, groups)
    e = [known(s, t)["r"] - p[t] for t in items(s) if known(s, t)]
    e = np.array(e)
    return np.column_stack([e, e[:, 0] + e[:, 1]])


# --- commands -------------------------------------------------------------------------------------

def check() -> None:
    """The array versions against the real ones."""
    from quant.data.ratings import League, Rating
    for s in (2018, 2024):
        ours, live = raw_prior(s, predict(s, ())), rt.load_prior(s)
        d = season(s)
        gap = max(abs(ours[0][d["ix"][t]][k] - v[q]) for t, v in live.items() for k, q in enumerate(("adjoe", "adjde", "adjt")))
        print(f"{s}: live prior rebuilt, biggest gap to quant/data/priors {gap:.3f} ({len(live)} teams, ours {ours[1].sum()})")
        W = walk(s, *LIVE)
        for day in np.unique(d["day"])[[0, 3, 40, 110]]:
            prof = rt.compute(gamelog.load(s), date.fromordinal(int(day)), live)
            k = np.flatnonzero(d["day"] == day)
            iso = date.fromordinal(int(day)).isoformat()
            fac, lgf = edge.team_factors(gamelog.load(s), iso)
            R = {t: Rating(t, p["conf"], "", 0, p["adjoe"], p["adjde"], p["adjt"], 0.0) for t, p in prof.items()}
            lg, worst, n = League(sum(r.adjoe for r in R.values()) / len(R), sum(r.adjt for r in R.values()) / len(R)), [0, 0, 0], 0
            minor = edge.minor_post_teams(gamelog.load(s), s, iso)
            for i in k:
                r = d["rows"][i]
                h, a = R.get(r["home"]), R.get(r["away"])
                if not h or not a:
                    continue
                n += 1
                worst[0] = max(worst[0], abs(W["H"][i][0] - h.adjoe), abs(W["A"][i][1] - a.adjde), abs(W["H"][i][2] - h.adjt))
                if fac:
                    fh, fa = (fac.get(t) or edge.league_team(lgf) for t in (r["home"], r["away"]))
                    m, t = edge.project(h, a, lg, r["neutral"], fh, fa, lgf, int(d["sday"][i]), d["conf"][r["home"]] == d["conf"][r["away"]],
                                        late=edge.is_late(iso), minor_post=edge.minor_postseason(s, iso, r["home"], r["away"], r["neutral"], minor))
                    worst[1], worst[2] = max(worst[1], abs(m - W["m"][i])), max(worst[2], abs(t - W["t"][i]))
            print(f"  {iso}: {n} games, biggest gap in a rating {worst[0]:.3f}, margin {worst[1]:.3f}, total {worst[2]:.3f}")
    for s in range(FIRST, 2027):
        f = ncaa(s)
        print(f"  {s} NCAA field read from the log:", "none" if f is None else f"{len(f)} teams, {max(f, key=lambda t: f[t][1])} won it")


def choose(verbose: bool = True):
    kept, res = (), {}

    def line(label, G, ref):
        by = [G["dm"][G["season"] == s].mean() - (ref["dm"][ref["season"] == s].mean() if ref else 0) for s in EXPLORE]
        d = G["dm"].mean() - (ref["dm"].mean() if ref else 0)
        e = G["sday"] < EARLY
        de = G["dm"][e].mean() - (ref["dm"][ref["sday"] < EARLY].mean() if ref else 0)
        dt = G["dt"].mean() - (ref["dt"].mean() if ref else 0)
        ok = d < 0 and sum(x < 0 for x in by) >= 4
        if verbose:
            print(f"  {label:<14}{d:+7.3f}  {de:+7.3f}  {dt:+7.3f}   " + " ".join(f"{x:+6.2f}" for x in by) + ("   keep" if ok else "   drop"))
        return ok
    G0 = games(EXPLORE, LIVE)
    if verbose:
        e = G0["sday"] < EARLY
        print(f"Live prior, 2018-2023: {len(G0['dm'])} games ({e.sum()} in the first 60 days); squared error of the margin "
              f"{((G0['margin'] - G0['m0']) ** 2).mean():.2f} ({((G0['margin'] - G0['m0']) ** 2)[e].mean():.2f} in the first 60 days), "
              f"total {((G0['total'] - G0['t0']) ** 2).mean():.2f}")
        print("\nSTEP ONE. Error predicting the final rating (root mean square), 2018-2023, all teams known both seasons")
        print(f"  {'':<14}{'net':>8}{'offense':>9}{'defense':>9}{'pace':>8}")
        for g in [(), ("own",)] + [("own", x) for x in GROUPS[1:-1]] + [GROUPS[:-1]]:
            E = np.vstack([step_one(s, g) for s in EXPLORE])
            r = np.sqrt((E ** 2).mean(0))
            print(f"  {(name(g) if len(g) < 4 else 'all of them'):<14}{r[3]:>8.3f}{r[0]:>9.3f}{r[1]:>9.3f}{r[2]:>8.3f}" + (f"   n={len(E)}" if not g else ""))
        print("\nSTEP TWO. Change in squared error a game against what is kept so far (margin; margin first 60 days; total; margin by season)")
        print(f"  {'group':<14}{'all':>7}  {'first60':>7}  {'total':>7}   " + " ".join(f"{s:>6}" for s in EXPLORE))
    ref = None
    for g in GROUPS:
        G = games(EXPLORE, (kept + (g,), C.PRIOR_GAMES))
        if line(g, G, ref):
            kept, ref = kept + (g,), G
    if verbose:
        print(f"\nKept: {name(kept)}\n  {'worth':<14}{'all':>7}  {'first60':>7}  {'total':>7}  (against the live prior)")
    for w in GAMES_GRID:
        G = games(EXPLORE, (kept, float(w)))
        e = G["sday"] < EARLY
        res[w] = G["dm"].mean()
        if verbose:
            print(f"  {w:<14}{G['dm'].mean():+7.3f}  {G['dm'][e].mean():+7.3f}  {G['dt'].mean():+7.3f}   " + " ".join(f"{G['dm'][G['season'] == s].mean():+6.2f}" for s in EXPLORE))
    worth = float(min(res, key=res.get))
    if verbose:
        print(f"\nCHOSEN: {name(kept)}, worth {worth:g} games")
        table(EXPLORE, (kept, worth))
        market(EXPLORE, (kept, worth))
    return kept, worth


def table(seasons, arm) -> dict:
    G = games(seasons, arm)
    print(f"\n{'':<10}{'games':>7}{'live':>9}{'new':>9}   {'margin, all games':<26}{'n<60d':>6}   {'margin, first 60 days':<26}{'total, all games':<26}{'MAE live / new':>16}")
    for label, k in [(str(s), G["season"] == s) for s in seasons] + [("all", G["season"] > 0)]:
        e = k & (G["sday"] < EARLY)
        a, b = np.abs(G["margin"] - G["m0"])[k].mean(), np.abs(G["margin"] - G["m1"])[k].mean()
        print(f"  {label:<8}{k.sum():>7}{((G['margin'] - G['m0'])[k] ** 2).mean():>9.2f}{((G['margin'] - G['m1'])[k] ** 2).mean():>9.2f}   "
              f"{rng(boot(G['dm'][k], G['day'][k])):<26}{e.sum():>6}   {rng(boot(G['dm'][e], G['day'][e])):<26}{rng(boot(G['dt'][k], G['day'][k])):<26}{a:>8.3f} / {b:.3f}")
    late = G["sday"] >= EARLY
    if late.any():
        print(f"  after day 60, all seasons: margin {rng(boot(G['dm'][late], G['day'][late]))}, {late.sum()} games")
    scale(seasons, arm)
    return G


def scale(seasons, arm) -> None:
    """Both arms with the best scale from earlier seasons: is the gain knowledge, or only spread?"""
    phase = lambda G: np.digitize(G["sday"], (30, 60))  # noqa: E731
    Gs = {s: games([s], arm) for s in range(FIRST + 2, max(seasons) + 1)}
    v, day, early = [], [], []
    for s in seasons:
        G, past = Gs[s], [Gs[q] for q in Gs if q < s]
        P = {k: np.concatenate([p[k] for p in past]) for k in ("margin", "m0", "m1", "sday")}
        e = []
        for m in ("m0", "m1"):
            k = np.array([(P[m] * P["margin"])[phase(P) == p].sum() / (P[m] ** 2)[phase(P) == p].sum() for p in range(3)])
            e.append((G["margin"] - k[phase(G)] * G[m]) ** 2)
        v.append(e[1] - e[0]), day.append(G["day"]), early.append(G["sday"] < EARLY)
    v, day, early = map(np.concatenate, (v, day, early))
    print(f"  both arms rescaled from earlier seasons: all {rng(boot(v, day))}, first 60 days {rng(boot(v[early], day[early]))}")


def market(seasons, arm) -> None:
    """Gap share against each line, both arms, and whether the change itself knows anything the line doesn't."""
    from lab.studies.model_review import MARKETS
    G = games(seasons, arm)
    rows = [season(s)["rows"][i] for s, i in G["row"]]
    get = lambda f: np.array([np.nan if (x := f(r)) is None else x for r in rows], float)  # noqa: E731
    ok = lambda r: r["book"] in MARKETS  # noqa: E731
    dk = lambda r: r["book"] == "DraftKings"  # noqa: E731
    neg = lambda x: None if x is None else -x  # noqa: E731
    L = {"close": (get(lambda r: neg(r["close_spread"]) if ok(r) else None), get(lambda r: r["close_total"] if ok(r) else None)),
         "open": (get(lambda r: neg(r["open_spread"]) if dk(r) and r["close_spread"] is not None else None),
                  get(lambda r: r["open_total"] if dk(r) and r["close_total"] is not None else None))}
    print("\n  Share of the gap that is real, slope [95%]; 'change' = slope of (result - line) on (new - live)")

    def sl(x, y, day):
        _, ix = np.unique(day, return_inverse=True)
        a, b = np.bincount(ix, x * y), np.bincount(ix, x * x)
        pick = np.random.default_rng(1223).integers(0, len(a), (4000, len(a)))
        z = a[pick].sum(1) / b[pick].sum(1)
        return f"{a.sum() / b.sum():+.3f} [{np.quantile(z, .025):+.3f},{np.quantile(z, .975):+.3f}]"
    for which, (lm, lt) in L.items():
        for mk, line, y, a, b in (("spread", lm, G["margin"], G["m0"], G["m1"]), ("total", lt, G["total"], G["t0"], G["t1"])):
            for part, k in (("all", ~np.isnan(line)), ("first 60", ~np.isnan(line) & (G["sday"] < EARLY))):
                if k.sum() < 100:
                    continue
                r = (y - line)[k]
                print(f"  {which:<6}{mk:<7}{part:<9} n={k.sum():<6} live {sl((a - line)[k], r, G['day'][k])}  new {sl((b - line)[k], r, G['day'][k])}  "
                      f"change {sl((b - a)[k], r, G['day'][k])}  mean gap {np.abs(a - line)[k].mean():.2f} -> {np.abs(b - line)[k].mean():.2f}")


def holdout() -> None:
    arm = choose(False)
    print(f"Chosen on 2018-2023: {name(arm[0])}, worth {arm[1]:g} games")
    if arm == LIVE:
        return print("The live prior won. Dead; 2024-2027 not opened.")
    table(HOLDOUT, arm)
    market(DK, arm)


def slates(day, m, line, k) -> np.ndarray:
    """Each game's slate scale, as quant.model.core.calibrate fits it (here from closing lines)."""
    lo, hi = C.CALIBRATE_BOUNDS["spread"]
    out = np.ones(len(m))
    for d in np.unique(day[k]):
        q = k & (day == d)
        if q.sum() >= C.CALIBRATE_MIN_GAMES:
            out[day == d] = np.clip((m[q] @ line[q]) / (m[q] @ m[q]), lo, hi)
    return out


def after() -> None:
    """Made after the first run, holdout already seen: where the gain comes from. Changes no choice."""
    kept, worth = choose(False)
    steps = [(kept[:k + 1], C.PRIOR_GAMES) for k in range(len(kept))] + [(kept, worth), ((), worth)]
    for part, seasons in (("2018-2023", EXPLORE), ("2024-2027", HOLDOUT)):
        print(f"\n{part}: change in squared error of the margin against the live prior")
        for g, w in steps:
            G = games(seasons, (g, w))
            e = G["sday"] < EARLY
            print(f"  {name(g):<32}{w:>4g} games   all {rng(boot(G['dm'], G['day']))}   first 60 days {rng(boot(G['dm'][e], G['day'][e]))}")
        G = games(seasons, (kept, worth))
        print("  days     games   live error   new error   winners live / new     actual points per projected point, live / new")
        for lo, hi in ((0, 14), (14, 30), (30, 60), (60, 200)):
            k = (G["sday"] >= lo) & (G["sday"] < hi)
            y, a, b = G["margin"][k], G["m0"][k], G["m1"][k]
            print(f"  {lo:>3}-{hi - 1:<4}{k.sum():>6}{np.abs(y - a).mean():>12.2f}{np.abs(y - b).mean():>12.2f}{((a > 0) == (y > 0)).mean():>13.1%} / {((b > 0) == (y > 0)).mean():.1%}"
                  f"{(a @ y) / (a @ a):>22.2f} / {(b @ y) / (b @ b):.2f}")
        rows = [season(s)["rows"][i] for s, i in G["row"]]
        moved = np.array([bool(season(s)["conf"][r[x]] != (final(s - 1)["teams"].get(r[x]) or {}).get("conf")) for (s, _), r in zip(G["row"], rows)
                          for x in ("home", "away")]).reshape(-1, 2).any(1)
        gone = np.array([known(s - 1, r[x]) is None for (s, _), r in zip(G["row"], rows) for x in ("home", "away")]).reshape(-1, 2).any(1)
        e = G["sday"] < EARLY
        for label, k in (("a team absent last season", e & gone), ("a team that changed conference", e & moved & ~gone), ("neither", e & ~moved & ~gone)):
            print(f"  first 60 days, {label:<32} n={k.sum():<6} {rng(boot(G['dm'][k], G['day'][k]))}")
        c = np.array([np.nan if r["close_spread"] is None or r["book"] not in ("consensus", "DraftKings") else -r["close_spread"] for r in rows])
        k = ~np.isnan(c)
        if part != "2018-2023":
            k &= np.isin(G["season"], DK)
        slate = np.array([slates(G["day"], G[m], c, k) for m in ("m0", "m1")])
        dv = (G["margin"] - slate[1] * G["m1"]) ** 2 - (G["margin"] - slate[0] * G["m0"]) ** 2
        for label, q in (("all games with a close", k), ("first 60 days", k & e)):
            print(f"  scaled to each day's lines as the desk does, {label:<24} n={q.sum():<6} {rng(boot(dv[q], G['day'][q]))}")
        k &= e
        print(f"  first 60 days with a close, n={k.sum()}: average miss live {np.abs(G['margin'] - G['m0'])[k].mean():.2f}, new "
              f"{np.abs(G['margin'] - G['m1'])[k].mean():.2f}, close {np.abs(G['margin'] - c)[k].mean():.2f}")


def weights(s: int, groups: tuple) -> None:
    """The fitted recipe for season s in plain weights, for a team with every item known."""
    labels = {"older": ["2 back", "3 back", "4 back"], "conf": ["conference"], "finish": ["rank", "win share"], "trend": ["trend"],
              "late": ["late"], "post": ["field", "wins"], "program": ["program"]}
    for c, m in enumerate(fit(s, groups)):
        b, q0 = m["beta"][:m["nb"]].copy(), 0.0
        out, j = [], m["nb"]
        for lab, st in zip([x for g in groups for x in labels.get(g, [])], m["strip"]):
            if st is not None:
                w = m["beta"][j] / st[1]
                b -= w * st[0][1:]
                q0 -= w * st[0][0]
                out.append(f"{lab} {w:+.2f}")
                j += 1
        own = ["offense last year", "defense last year"] if c < 2 else ["pace last year"]
        print(f"  {('offense', 'defense', 'pace')[c]:<9}" + ", ".join([f"{n} {w:+.2f}" for n, w in zip(own, b)] + out) + f", constant {q0:+.2f}  (n={m['n']}; "
              f"with last season alone: " + ", ".join(f"{x:+.2f}" for x in m["beta"][:m["nb"]]) + ")")


def now() -> None:
    """The 2027 prior and today's ratings under the live and the chosen prior (rt.compute, the real thing)."""
    s, (kept, worth) = 2027, choose(False)
    for y in (2018, 2024, s):
        print(f"\nWeights for {y}")
        weights(y, kept)
    d, f, rows = season(s), final(s - 1), gamelog.load(s)
    out, asof = {}, date.fromordinal(int(d["day"][-1]) + 1)
    for label, g, w in (("live", (), C.PRIOR_GAMES), ("new", kept, worth)):
        P = {t: {"conf": d["conf"].get(t, ""), "adjoe": round(f["lo"] + v[0], 2), "adjde": round(f["lo"] - v[1], 2), "adjt": round(f["lt"] + v[2], 2)}
             for t, v in predict(s, g).items()}
        keep, C.PRIOR_GAMES = C.PRIOR_GAMES, w
        out[label] = (P, rt.compute(rows, asof, P))
        C.PRIOR_GAMES = keep
    OUT.mkdir(parents=True, exist_ok=True)
    import csv
    with (OUT / f"prior-{s}.csv").open("w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=rt.PRIOR_FIELDS)
        w.writeheader()
        w.writerows({"team": t, **v} for t, v in sorted(out["new"][0].items()))
    (A, a), (B, b) = out["live"], out["new"]
    net = lambda p: p["adjoe"] - p["adjde"]  # noqa: E731
    sd = lambda P: np.std([net(p) for p in P.values()])  # noqa: E731
    print(f"\n2027 prior: spread of net ratings {sd(A):.2f} live, {sd(B):.2f} new; average move {np.mean([abs(net(B[t]) - net(A[t])) for t in A]):.2f}")
    print("Teams the live prior leaves out:", {t: round(net(B[t]), 1) for t in B if t not in A})
    mv = sorted(A, key=lambda t: net(B[t]) - net(A[t]))
    show = lambda t: f"  {t:<22}{net(A[t]):+6.1f} -> {net(B[t]):+6.1f}   now #{a[t]['rank']:>3} -> #{b[t]['rank']:>3}  ({b[t]['record']})  net by season " + \
        " ".join(f"{(known(y, t) or {'net': np.nan})['net']:+.0f}" for y in range(s - 1, s - 5, -1))  # noqa: E731
    print("Preseason, biggest moves down:", *map(show, mv[:8]), "up:", *map(show, mv[::-1][:8]), sep="\n")
    print(f"\nTop 25 as of {asof} (net rating): new, with the live rank beside it")
    for t in sorted(b, key=lambda t: b[t]["rank"])[:25]:
        print(f"  {b[t]['rank']:>3} (live {a[t]['rank']:>3})  {t:<20}{b[t]['record']:>6}  {net(a[t]):+6.1f} -> {net(b[t]):+6.1f}")
    print("Out of the live top 25:", [t for t in a if a[t]["rank"] <= 25 < b[t]["rank"]])
    mv = sorted(b, key=lambda t: net(b[t]) - net(a[t]) if t in a else 0)
    row = lambda t: f"  {t:<22}{net(a[t]):+6.1f} -> {net(b[t]):+6.1f}  #{a[t]['rank']} -> #{b[t]['rank']} ({b[t]['record']})"  # noqa: E731
    print("Today's biggest moves down:", *map(row, mv[:8]), "up:", *map(row, mv[::-1][:8]), sep="\n")
    print(f"average move today {np.mean([abs(net(b[t]) - net(a[t])) for t in a]):.2f} net, {np.mean([abs(b[t]['rank'] - a[t]['rank']) for t in a]):.1f} places")


if __name__ == "__main__":
    {"check": check, "explore": choose, "holdout": holdout, "after": after, "now": now}[sys.argv[1] if len(sys.argv) > 1 else "explore"]()
