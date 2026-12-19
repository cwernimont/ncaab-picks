"""Predict DraftKings' open->close line move toward the edge model's side, and bet the open on it.

Every opener rule that wins does so because the line later moves our way
(lab/findings/2026-12-19-edge-rules.md). This study models that move directly from what
is known when the line opens, and asks whether a movement predictor picks better opener
bets than the plain gap thresholds (edge-spread-open gap 3+, edge-total-open gap 4+).

Data: shadow_replay's rows (2026 and 2027 to date, DraftKings open and close at real
prices, strategy_replay's line cleaning; edge projection fit walk-forward on earlier
seasons' results and calibrated to each slate's openers). Plus, per game: the efficiency
and four-factor projections from the same walk-forward fit (model_edge.fit_predict),
season-to-date team context from shadow.Teams (earlier games only), our power rank that
morning, and attention markers (power conference, our top 25, brand programs).

Target, per game and market: side s = the edge model's side at the open; `move` = points
the line moved toward s from open to close; `cover` = result vs the open from s.

Walk-forward blocks: B1 2026 Nov-Dec, B2 2026 Jan-Apr, B3 2027 Nov-Dec (to date).
Fold 1 trains on B1 and tests B2 (explore: every choice is made here). Fold 2 trains on
B1+B2 and tests B3 (holdout, looked at once).

    python -m lab.studies.line_movement            # everything
    python -m lab.studies.line_movement rule       # the frozen rule only
"""
import math
import pickle
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

from lab.studies import shadow_replay as SR
from lab.studies.strategy_replay import bet, summary
from quant import config as C
from quant.betting import shadow
from quant.data import gamelog

OUT = Path(__file__).resolve().parents[1] / "out" / "linemove"
POWER = {"ACC", "B12", "B10", "SEC", "BE"}
# Public "brand" programs, fixed before looking (blue bloods plus the most-bet programs).
BRANDS = {"Duke", "North Carolina", "Kentucky", "Kansas", "UCLA", "Indiana", "Michigan St.", "Gonzaga", "Arizona",
          "Villanova", "Syracuse", "Louisville", "Connecticut", "Michigan", "Ohio St.", "Florida", "Texas",
          "Alabama", "Auburn", "Purdue", "Tennessee", "Arkansas", "Baylor", "Houston", "St. John's"}
GAP_RULE = {"spread": 3.0, "total": 4.0}


def block(g: dict) -> str:
    if g["season"] == 2026:
        return "B1" if g["date"] < "2026-01-01" else "B2"
    return "B3"


def implied(p: float | None) -> float | None:
    if p is None:
        return None
    return 100 / (100 + p) if p > 0 else -p / (-p + 100)


# --- other projections, same walk-forward fit as shadow_replay's edge --------------------------

def projections() -> dict[str, dict]:
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "proj.pkl"
    if f.exists() and all(f.stat().st_mtime >= gamelog.path(s).stat().st_mtime for s in SR.SEASONS):
        return pickle.loads(f.read_bytes())
    from lab.studies import model_edge
    rows = model_edge.frame()
    out = {}
    for s in SR.SEASONS:
        train = [g for g in rows if g["season"] < s]
        test = [g for g in rows if g["season"] == s]
        P = model_edge.fit_predict(train, test)
        for i, g in enumerate(test):
            out[g["game_id"]] = {k: (float(P[k][0][i]), float(P[k][1][i])) for k in ("base", "ff", "edge")}
    f.write_bytes(pickle.dumps(out))
    return out


# --- one row per game and market -----------------------------------------------------------------

def dataset() -> list[dict]:
    rows = SR.rows()
    proj = projections()
    ctx, conf, start = {}, {}, {}
    for season in SR.SEASONS:
        log = sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"]))
        start[season] = date.fromisoformat(log[0]["date"])
        T = shadow.Teams()
        i = 0
        for day in sorted({r["date"] for r in log}):
            while i < len(log) and log[i]["date"] < day:
                T.add(log[i])
                i += 1
            j = i
            while j < len(log) and log[j]["date"] == day:
                r = log[j]
                j += 1
                ctx[r["game_id"]] = (T.context(r["home"]), T.context(r["away"]))
                conf[r["game_id"]] = (C.D1_CONFERENCES.get(r["home_conf"], ""), C.D1_CONFERENCES.get(r["away_conf"], ""))
    slate = defaultdict(int)
    for g in rows:
        if g["open_spread"] is not None or g["open_total"] is not None:
            slate[g["date"]] += 1
    out = []
    for g in rows:
        if g.get("em_open") is None or g["book"] != "DraftKings":
            continue
        h, a = ctx.get(g["game_id"], ({}, {}))
        hc, ac = conf.get(g["game_id"], ("", ""))
        p = proj.get(g["game_id"])
        d = date.fromisoformat(g["date"])
        common = {"g": g, "block": block(g), "season": g["season"], "date": g["date"],
                  "dow": d.weekday(), "weekend": float(d.weekday() >= 5), "slate": slate[g["date"]],
                  "sday": (d - date(g["season"] - 1, 11, 1)).days, "neutral": float(g["neutral"]),
                  "conf_game": float(g["conf_game"])}
        for market in ("spread", "total"):
            if market == "spread":
                o, c = g["open_spread"], g["close_spread"]
                if o is None or c is None or g["open_home_price"] is None:
                    continue
                gap = g["em_open"] + o
                s = "home" if gap > 0 else "away"
                sg = 1.0 if s == "home" else -1.0
                move = sg * (o - c)
                if abs(gap) > C.MAX_RAW_EDGE["spread"] or abs(o) > C.MAX_ABS_SPREAD:
                    continue
                pa, pb = implied(g["open_home_price"]), implied(g["open_away_price"] or -110)
                base_gap = sg * (g["m_open"] + o)
                dis = sg * ((p["ff"][0] - p["base"][0]) if p else 0.0)
                me, them = (h, a) if s == "home" else (a, h)
                mr, tr = (g["h_rank"], g["a_rank"]) if s == "home" else (g["a_rank"], g["h_rank"])
                mc, tc = (hc, ac) if s == "home" else (ac, hc)
                mt, tt = (g["home"], g["away"]) if s == "home" else (g["away"], g["home"])
                row = {**common, "market": market, "side": s, "gap": abs(gap), "base_gap": base_gap, "dis": dis,
                       "skew": sg * (pa - pb), "vig": pa + pb - 1, "line": sg * o,  # side's spread (+ = dog)
                       "abs_line": abs(o), "is_home": float(s == "home"),
                       "fav": float(sg * o < 0),
                       "pow_me": float(mc in POWER), "pow_them": float(tc in POWER),
                       "top_me": float(mr <= 25), "top_them": float(tr <= 25),
                       "brand_me": float(mt in BRANDS), "brand_them": float(tt in BRANDS),
                       "rank_me": mr, "rank_them": tr,
                       "streak_me": me.get("ats_streak") or 0, "streak_them": them.get("ats_streak") or 0,
                       "atsr_me": me.get("ats_rate") if me.get("ats_rate") is not None else 0.5,
                       "atsr_them": them.get("ats_rate") if them.get("ats_rate") is not None else 0.5,
                       "level": abs(o)}
            else:
                o, c = g["open_total"], g["close_total"]
                if o is None or c is None or g["open_over_price"] is None:
                    continue
                gap = g["et_open"] - o
                s = "over" if gap > 0 else "under"
                sg = 1.0 if s == "over" else -1.0
                move = sg * (c - o)
                if abs(gap) > C.MAX_RAW_EDGE["total"]:
                    continue
                po, pu = implied(g["open_over_price"]), implied(g["open_under_price"] or -110)
                base_gap = sg * (g["t_open"] - o)
                dis = sg * ((p["ff"][1] - p["base"][1]) if p else 0.0)
                ov = [x.get("over_avg") for x in (h, a) if x.get("over_avg") is not None]
                row = {**common, "market": market, "side": s, "gap": abs(gap), "base_gap": base_gap, "dis": dis,
                       "skew": sg * (po - pu), "vig": po + pu - 1, "line": o, "abs_line": abs(g["close_spread"] or 0),
                       "is_home": float(s == "over"), "fav": 0.0,
                       "pow_me": float(hc in POWER), "pow_them": float(ac in POWER),
                       "top_me": float(g["h_rank"] <= 25), "top_them": float(g["a_rank"] <= 25),
                       "brand_me": float(g["home"] in BRANDS), "brand_them": float(g["away"] in BRANDS),
                       "rank_me": g["h_rank"], "rank_them": g["a_rank"],
                       "streak_me": sg * (sum(ov) / len(ov) if ov else 0.0),  # teams' recent over/under trend
                       "streak_them": 0.0,
                       "atsr_me": sg * (sum(x.get("ou_rate") or .5 for x in (h, a)) / 2 - .5),
                       "atsr_them": 0.0, "level": o}
            row["move"] = move
            row["clv"] = move
            res = bet(g, market, s, "open")
            row["bet"] = res
            row["cover"] = res["res"] if res else None
            out.append(row)
    return out


FEATS = ["gap", "base_gap", "dis", "skew", "vig", "line", "abs_line", "is_home", "fav", "neutral", "conf_game",
         "pow_me", "pow_them", "top_me", "top_them", "brand_me", "brand_them", "rank_me", "rank_them",
         "streak_me", "streak_them", "atsr_me", "atsr_them", "level", "dow", "weekend", "slate", "sday"]
# gap interactions for the linear models: does the share of the gap the market closes depend on attention/time?
INTER = ["pow_me", "pow_them", "top_me", "top_them", "brand_me", "brand_them", "weekend", "neutral", "conf_game"]


# What the live shadow view has (no efficiency/four-factor projections, no power rank, no slate size).
VIEW = ["gap", "skew", "vig", "line", "abs_line", "is_home", "fav", "neutral", "conf_game", "pow_me", "pow_them",
        "brand_me", "brand_them", "streak_me", "streak_them", "atsr_me", "atsr_them", "level", "dow", "weekend", "sday"]
VIEW_INTER = ["pow_me", "pow_them", "brand_me", "brand_them", "weekend", "neutral", "conf_game"]
COMPACT = ["gap", "gap*sday", "skew"]  # pre-specified: the gap, its season-day interaction, the opener's juice


def X(rows: list[dict], inter: bool = True, feats=None, inters=None) -> np.ndarray:
    feats, inters = feats or FEATS, INTER if inters is None else inters
    A = np.array([[r[f] for f in feats] for r in rows], float)
    if inter:
        gi = feats.index("gap")
        extra = [A[:, gi] * A[:, feats.index(f)] for f in inters] + [A[:, gi] * A[:, feats.index("sday")] / 30]
        if "slate" in feats:
            extra.append(A[:, gi] * A[:, feats.index("slate")] / 50)
        A = np.column_stack([A] + extra)
    return A


def Xc(rows: list[dict]) -> np.ndarray:
    return np.array([[r["gap"], r["gap"] * r["sday"] / 30, r["skew"]] for r in rows], float)


# --- the models ----------------------------------------------------------------------------------

def fit_models(train: list[dict]):
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    y = np.array([r["move"] for r in train])
    gap = np.array([[r["gap"]] for r in train])
    M = {}
    M["lin-gap"] = make_pipeline(StandardScaler(), Ridge(alpha=1e-6)).fit(gap, y)
    M["ridge"] = make_pipeline(StandardScaler(), Ridge(alpha=50.0)).fit(X(train), y)
    M["logit"] = make_pipeline(StandardScaler(), LogisticRegression(C=0.05, max_iter=2000)).fit(X(train), y >= 1)
    M["hgb"] = HistGradientBoostingRegressor(max_depth=3, max_iter=150, learning_rate=0.05, min_samples_leaf=60,
                                             l2_regularization=1.0, random_state=0).fit(X(train, False), y)
    yc = np.array([r["cover"] for r in train])
    M["ridge-cover"] = make_pipeline(StandardScaler(), Ridge(alpha=50.0)).fit(X(train), yc)
    M["ridge-view"] = make_pipeline(StandardScaler(), Ridge(alpha=50.0)).fit(X(train, True, VIEW, VIEW_INTER), y)
    M["compact"] = Ridge(alpha=1e-6).fit(Xc(train), y)
    return M


def predict(M, rows):
    out = {"gap": np.array([r["gap"] for r in rows])}
    out["lin-gap"] = M["lin-gap"].predict(np.array([[r["gap"]] for r in rows]))
    out["ridge"] = M["ridge"].predict(X(rows))
    out["logit"] = M["logit"].predict_proba(X(rows))[:, 1]
    out["hgb"] = M["hgb"].predict(X(rows, False))
    out["ridge-cover"] = M["ridge-cover"].predict(X(rows))
    out["ridge-view"] = M["ridge-view"].predict(X(rows, True, VIEW, VIEW_INTER))
    out["compact"] = M["compact"].predict(Xc(rows))
    return out


def corr(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(np.corrcoef(a, b)[0, 1]) if len(a) > 2 and a.std() > 0 and b.std() > 0 else float("nan")


def line(label: str, bs: list[dict]) -> str:
    bs = [b for b in bs if b]
    if not bs:
        return f"  {label:<40} n=0"
    s = summary(bs)
    return (f"  {label:<40} n={s['n']:<5} {s['w']}-{s['l']} {s['win']:.1%} ROI {s['roi']:+.1%} ±{s['roi_ci']:.1%}"
            f"  CLV {s['clv']:+.2f}")


FOLDS = (("fold 1 (explore)", ("B1",), "B2"), ("fold 2 (holdout)", ("B1", "B2"), "B3"))
SHARES = (0.5, 0.3, 0.15)  # bet the top share of games by predicted move (volume-matched comparisons)


def run(data: list[dict], folds=FOLDS) -> dict:
    res = {}
    for market in ("spread", "total"):
        D = [r for r in data if r["market"] == market]
        for name, tr_b, te_b in folds:
            tr = [r for r in D if r["block"] in tr_b]
            te = [r for r in D if r["block"] == te_b]
            M = fit_models(tr)
            P = predict(M, te)
            mv = np.array([r["move"] for r in te])
            cv = np.array([r["cover"] for r in te])
            print(f"\n== {market}, {name}: train {'+'.join(tr_b)} n={len(tr)}, test {te_b} n={len(te)} ==")
            b = M["lin-gap"][-1].coef_[0] / M["lin-gap"][0].scale_[0]
            a = M["lin-gap"][-1].intercept_ - b * M["lin-gap"][0].mean_[0]
            bt = np.polyfit([r["gap"] for r in te], mv, 1)
            print(f"  share of the gap the market closes (move = a + b*gap): train b={b:.3f} a={a:+.2f}; "
                  f"test b={bt[0]:.3f} a={bt[1]:+.2f}; mean move test {mv.mean():+.2f}, "
                  f"moves >=1 toward us {np.mean(mv >= 1):.1%}")
            print(f"  {'predictor':<12} corr(move) corr(cover-at-open)")
            for k, p in P.items():
                print(f"  {k:<12} {corr(p, mv):+.3f}     {corr(p, cv):+.3f}")
            # betting: the gap rule, then each predictor at matched volume and at fixed move thresholds
            gr = [r["bet"] for r in te if r["gap"] >= GAP_RULE[market]]
            print(line(f"gap rule (gap >= {GAP_RULE[market]:g})", gr))
            print(line("every game (model side)", [r["bet"] for r in te]))
            for k in ("gap", "lin-gap", "ridge", "logit", "hgb", "ridge-cover", "ridge-view", "compact"):
                p = P[k]
                for sh in SHARES:
                    cut = np.quantile(p, 1 - sh)
                    print(line(f"{k} top {sh:.0%}", [r["bet"] for r, x in zip(te, p) if x >= cut]))
                if len(gr):  # same number of bets as the gap rule
                    cut = np.sort(p)[-len(gr)]
                    pick = [r["bet"] for r, x in zip(te, p) if x >= cut]
                    print(line(f"{k} matched to gap rule", pick))
                    res[(market, name, k, "matched")] = summary([x for x in pick if x])
            for k in ("ridge", "hgb", "ridge-view", "compact"):
                for th in (0.5, 1.0, 1.25, 1.5, 2.0, 2.5):
                    print(line(f"{k} predicted move >= {th}", [r["bet"] for r, x in zip(te, P[k]) if x >= th]))
            # gap rule split by predicted move (does the predictor add to the gap rule?)
            for k in ("ridge", "hgb", "ridge-view", "compact"):
                gp = [(r, x) for r, x in zip(te, P[k]) if r["gap"] >= GAP_RULE[market]]
                if gp:
                    med = float(np.median([x for _, x in gp]))
                    print(line(f"gap rule & {k} above its median ({med:+.2f})", [r["bet"] for r, x in gp if x >= med]))
                    print(line(f"gap rule & {k} below", [r["bet"] for r, x in gp if x < med]))
            if name.startswith("fold 1"):
                print("  compact coefs (gap, gap*sday/30, skew), intercept:",
                      np.round(M["compact"].coef_, 3), round(float(M["compact"].intercept_), 3))
            if name.startswith("fold 2"):
                imp = permutation(M["hgb"], te, mv)
                print("  hgb permutation importance (test, corr drop): "
                      + ", ".join(f"{f} {v:+.3f}" for f, v in imp[:8]))
                rc = M["ridge"][-1].coef_
                names = FEATS + [f"gap*{f}" for f in INTER] + ["gap*sday", "gap*slate"]
                top = sorted(zip(names, rc), key=lambda t: -abs(t[1]))[:10]
                print("  ridge standardized coefs (fold 2): " + ", ".join(f"{n} {c:+.2f}" for n, c in top))
    return res


def permutation(model, te, y, seed=0) -> list[tuple[str, float]]:
    rng = np.random.default_rng(seed)
    A = X(te, False)
    base = corr(model.predict(A), y)
    out = []
    for j, f in enumerate(FEATS):
        B = A.copy()
        B[:, j] = rng.permutation(B[:, j])
        out.append((f, base - corr(model.predict(B), y)))
    return sorted(out, key=lambda t: -t[1])


def descriptive(data: list[dict]) -> None:
    """Who moves: mean move toward the model side by segment, explore blocks only (B1+B2)."""
    print("\n== Mean move toward the edge side, 2026 (B1+B2), by segment ==")
    for market in ("spread", "total"):
        D = [r for r in data if r["market"] == market and r["block"] in ("B1", "B2")]
        def seg(label, f):
            s = [r for r in D if f(r)]
            if s:
                m = np.array([r["move"] for r in s])
                print(f"  {market:<6} {label:<34} n={len(s):<5} move {m.mean():+.2f} ±{1.96 * m.std() / math.sqrt(len(m)):.2f}"
                      f"  >=1 {np.mean(m >= 1):.0%}")
        for lo, hi in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 6), (6, 99)):
            seg(f"gap {lo}-{hi}", lambda r, lo=lo, hi=hi: lo <= r["gap"] < hi)
        seg("gap 3+ both power conf", lambda r: r["gap"] >= 3 and r["pow_me"] and r["pow_them"])
        seg("gap 3+ neither power conf", lambda r: r["gap"] >= 3 and not r["pow_me"] and not r["pow_them"])
        seg("gap 3+ any top-25", lambda r: r["gap"] >= 3 and (r["top_me"] or r["top_them"]))
        seg("gap 3+ any brand", lambda r: r["gap"] >= 3 and (r["brand_me"] or r["brand_them"]))
        seg("gap 3+ weekend", lambda r: r["gap"] >= 3 and r["weekend"])
        seg("gap 3+ weekday", lambda r: r["gap"] >= 3 and not r["weekend"])
        seg("gap 3+ skew toward us (>0.02)", lambda r: r["gap"] >= 3 and r["skew"] > 0.02)
        seg("gap 3+ skew against us (<-0.02)", lambda r: r["gap"] >= 3 and r["skew"] < -0.02)
        seg("gap 3+ base agrees (base gap>=2)", lambda r: r["gap"] >= 3 and r["base_gap"] >= 2)
        seg("gap 3+ base disagrees (base<1)", lambda r: r["gap"] >= 3 and r["base_gap"] < 1)
        if market == "spread":
            seg("gap 3+ our side dog", lambda r: r["gap"] >= 3 and r["line"] > 0)
            seg("gap 3+ our side fav", lambda r: r["gap"] >= 3 and r["line"] < 0)
        else:
            seg("gap 3+ over", lambda r: r["gap"] >= 3 and r["side"] == "over")
            seg("gap 3+ under", lambda r: r["gap"] >= 3 and r["side"] == "under")


# --- the implementable rule: gap rule + compact move score, coefficients frozen per fold -----------

# Thresholds fixed on fold 1 (explore, B2) before fold 2 was read: stand-alone score cut in points of
# predicted move, and the filter = gap rule AND score >= the median score of the training block's
# gap-rule games (a fixed number per fit).
SCORE_CUT = {"spread": 1.25, "total": 1.5}


def weeks(bs: list[dict]) -> float:
    """Calendar weeks the bets span, summed per block (B1, B2, B3), so the off-season doesn't count."""
    by = defaultdict(list)
    for b in bs:
        by[block(b["g"])].append(b["date"])
    return max(sum(((date.fromisoformat(max(d)) - date.fromisoformat(min(d))).days + 1) / 7 for d in by.values()), 1)


def rule_line(label: str, bs: list[dict]) -> str:
    bs = [b for b in bs if b]
    return line(label, bs) + (f"  {len(bs) / weeks(bs):.0f}/wk" if bs else "")


def rules(data: list[dict], folds=FOLDS) -> dict:
    from sklearn.linear_model import Ridge
    frozen = {}
    for market in ("spread", "total"):
        D = [r for r in data if r["market"] == market]
        wf = defaultdict(list)
        print(f"\n== {market}: frozen compact score (move = a + b1*gap + b2*gap*sday/30 + b3*skew) ==")
        for name, tr_b, te_b in folds:
            tr = [r for r in D if r["block"] in tr_b]
            te = [r for r in D if r["block"] == te_b]
            m = Ridge(alpha=1e-6).fit(Xc(tr), np.array([r["move"] for r in tr]))
            coef = [round(float(m.intercept_), 3)] + [round(float(c), 3) for c in m.coef_]
            score = lambda rows: Xc(rows) @ np.array(coef[1:]) + coef[0]
            gtr = [r for r in tr if r["gap"] >= GAP_RULE[market]]
            med = round(float(np.median(score(gtr))), 2)
            frozen[(market, te_b)] = {"coef": coef, "filter_cut": med}
            sc = score(te)
            sel = {
                "gap rule": [r["bet"] for r in te if r["gap"] >= GAP_RULE[market]],
                f"score >= {SCORE_CUT[market]}": [r["bet"] for r, x in zip(te, sc) if x >= SCORE_CUT[market]],
                f"gap rule & score >= {med}": [r["bet"] for r, x in zip(te, sc)
                                               if r["gap"] >= GAP_RULE[market] and x >= med],
                f"gap rule & score < {med}": [r["bet"] for r, x in zip(te, sc)
                                              if r["gap"] >= GAP_RULE[market] and x < med],
            }
            print(f"  {name}: coef (a, gap, gap*sday/30, skew) = {coef}; filter cut {med}; "
                  f"corr(score, move) {corr(sc, [r['move'] for r in te]):+.3f}")
            for k, bs in sel.items():
                print(rule_line(f"{te_b} {k}", bs))
                wf[k.split(" >= ")[0].split(" < ")[0] + (" >=" if ">=" in k else " <" if "<" in k else "")] += bs
        print("  walk-forward (B2 + B3):")
        for k, bs in wf.items():
            print(rule_line(k, bs))
    return frozen


# --- where the move comes from: the efficiency part of the gap vs the edge model's extra part ---------

EXTRA_CUTS = (0.0, 1.0, 1.5, 2.0)  # 1.5 written down before the first look; the rest for robustness


def extra(r: dict) -> float:
    """Points of the edge gap (toward the edge side) that the efficiency model doesn't have:
    the 3P-luck, four-factor and totals terms. Both projections calibrated to the opening slate."""
    return r["gap"] - r["base_gap"]


def luck_part(data: list[dict]) -> None:
    print("\n== move and cover-at-open on the two parts of the gap (OLS per block; points per point) ==")
    for market in ("spread", "total"):
        for b in ("B1", "B2", "B3"):
            D = [r for r in data if r["market"] == market and r["block"] == b]
            A = np.column_stack([np.ones(len(D)), [r["base_gap"] for r in D], [extra(r) for r in D]])
            mv = np.linalg.lstsq(A, np.array([r["move"] for r in D]), rcond=None)[0]
            cv = np.linalg.lstsq(A, np.array([r["cover"] for r in D]), rcond=None)[0]
            sk = [r["skew"] for r in D]
            print(f"  {market:<6} {b} n={len(D):<5} move: efficiency {mv[1]:+.3f} extra {mv[2]:+.3f} | "
                  f"cover: efficiency {cv[1]:+.3f} extra {cv[2]:+.3f} | corr(opener skew, move) "
                  f"{corr(sk, [r['move'] for r in D]):+.3f}, (skew, cover) {corr(sk, [r['cover'] for r in D]):+.3f}")
    print("\n== gap rule split by the extra part ==")
    for market in ("spread", "total"):
        for k in EXTRA_CUTS:
            allb = []
            for b in ("B1", "B2", "B3"):
                bs = [r["bet"] for r in data if r["market"] == market and r["block"] == b
                      and r["gap"] >= GAP_RULE[market] and extra(r) >= k]
                print(rule_line(f"{market} {b} gap rule & extra >= {k}", bs))
                allb += bs
            print(rule_line(f"{market} B1-B3 gap rule & extra >= {k}", allb))
        for b in ("B1", "B2", "B3"):
            print(rule_line(f"{market} {b} gap rule & extra < 1.5", [
                r["bet"] for r in data if r["market"] == market and r["block"] == b
                and r["gap"] >= GAP_RULE[market] and extra(r) < 1.5]))


# --- proposed shadow rules, in quant/betting/shadow.py's Rule format (standard library only) ---------
# They need one thing the live view lacks: the efficiency projection calibrated to the same slate
# (view keys m_eff / t_eff). That is a Betting/Model hand-off; until then they run here only.

def _implied(p):
    return 100 / (100 + p) if p > 0 else -p / (100 - p)


def _edge_luck(market, gap, extra=1.5):
    """Edge side at the opener, gap `gap`+, of which `extra`+ points come from the edge model's 3P-luck,
    four-factor and totals terms rather than the efficiency model (lab/findings/2026-12-19-line-movement.md)."""
    edge = shadow._edge(market, gap)

    def pick(g):
        s = edge(g)
        if s is None:
            return None
        sg = 1 if s in ("home", "over") else -1
        if market == "spread":
            e, e_eff = g["m"] + g["line"]["home_spread"], g["m_eff"] + g["line"]["home_spread"]
        else:
            e, e_eff = g["t"] - g["line"]["total"], g["t_eff"] - g["line"]["total"]
        return s if abs(e) - sg * e_eff >= extra else None
    return pick


# Compact move score, coefficients fit on 2026 (B1+B2) and frozen; cut = median over 2026 gap-rule games.
MOVE_SCORE = {"a": -0.051, "gap": 0.165, "gap_sday": 0.045, "skew": 10.245, "cut": 1.02}


def _move_score_spread(g):
    """Edge spread side at the opener, gap 3+, and predicted open->close move toward it >= 1.02 points."""
    s = shadow._edge("spread", 3)(g)
    ph, pa = g["open"].get("home_price"), g["open"].get("away_price") or -110
    if s is None or ph is None:
        return None
    skew = (_implied(ph) - _implied(pa)) * (1 if s == "home" else -1)
    e = abs(g["m"] + g["line"]["home_spread"])
    d = date.fromisoformat(g["date"])
    sday = (d - date(d.year if d.month >= 7 else d.year - 1, 11, 1)).days
    k = MOVE_SCORE
    return s if k["a"] + k["gap"] * e + k["gap_sday"] * e * sday / 30 + k["skew"] * skew >= k["cut"] else None


PROPOSED = [
    shadow.Rule("edge-luck-spread-open", "Edge spread side at the opener, gap 3+, 1.5+ of it from luck/four-factor terms",
                "spread", "open", _edge_luck("spread", 3), "lab/findings/2026-12-19-line-movement.md", "2026-2027",
                evidence="walk-forward", open_only=True),
    shadow.Rule("edge-luck-total-open", "Edge total side at the opener, gap 4+, 1.5+ of it from luck/four-factor/totals terms",
                "total", "open", _edge_luck("total", 4), "lab/findings/2026-12-19-line-movement.md", "2026-2027",
                evidence="walk-forward", open_only=True),
    shadow.Rule("move-score-spread-open", "Edge spread side at the opener, gap 3+, predicted move toward it 1.02+ points",
                "spread", "open", _move_score_spread, "lab/findings/2026-12-19-line-movement.md", "2026",
                evidence="walk-forward", open_only=True),
]


def verify() -> None:
    """Run the proposed rules through shadow.view / shadow.fire on the replay rows (with m_eff / t_eff
    added to the view) and grade at DraftKings' opener, per block."""
    from quant.betting import markets
    by = defaultdict(list)
    for g in SR.rows():
        if g.get("em_open") is None:
            continue
        ln = SR._line(g, "open")
        v = shadow.view(day=g["date"], game_id=g["game_id"], home=g["home"], away=g["away"], neutral=g["neutral"],
                        entry=ln, opened=ln, m=g["em_open"], t=g["et_open"], h={}, a={}, h_conf="", a_conf="")
        v["m_eff"], v["t_eff"] = g["m_open"], g["t_open"]
        for rule in PROPOSED:
            side = shadow.fire(rule, v)
            if side is None:
                continue
            line_ = shadow.side_line(ln, rule.market, side)
            price = shadow.side_price(ln, side) or C.DEFAULT_PRICE
            res = markets.grade(rule.market, side, line_, g["h_pts"], g["a_pts"])
            close = shadow.side_line(SR._line(g, "close"), rule.market, side)
            clv = None if close is None else (close - line_ if rule.market == "total" and side == "over" else line_ - close)
            by[rule.id].append({"g": g, "date": g["date"], "res": {"W": 1, "L": -1}.get(res, 0), "units": 1.0,
                                "price": price, "clv": clv,
                                "profit": markets.payout(price) if res == "W" else -1.0 if res == "L" else 0.0})
    print("\n== proposed rules through shadow.fire (view + m_eff/t_eff), DraftKings opener ==")
    for rule in PROPOSED:
        for b in ("B1", "B2", "B3"):
            print(rule_line(f"{rule.id} {b}", [x for x in by[rule.id] if block(x["g"]) == b]))
        print(rule_line(f"{rule.id} all", by[rule.id]))


def main() -> None:
    data = dataset()
    n = defaultdict(int)
    for r in data:
        n[(r["market"], r["block"])] += 1
    print("rows:", dict(sorted(n.items())))
    args = sys.argv[1:]
    if not args or "describe" in args:
        descriptive(data)
    if not args or "models" in args:
        run(data)
    if "explore" in args:
        run(data, FOLDS[:1])
    if "explore-rules" in args:
        rules(data, FOLDS[:1])
    if not args or "rule" in args:
        rules(data)
    if not args or "luck" in args:
        luck_part(data)
    if not args or "verify" in args:
        verify()


if __name__ == "__main__":
    main()
