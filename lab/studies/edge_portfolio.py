"""Edge portfolio (#12): grade every lead and seven mechanism-first families walk-forward,
season by season, then combine what survives into a portfolio graded the same way.

Walk-forward: each test unit is graded with a side (and threshold) chosen only from
earlier units. Closing-line rules use seasons (2015-2023, 2026, 2027; 2024-25 have no
lines). Opening-line rules exist only for DraftKings 2026-27, so they use four blocks:
2026 Nov-Dec, 2026 Jan-Feb, 2026 Mar-Apr, 2027 Nov-Dec. Prices: DraftKings' where we
have them (2026-27), -110 before. Data cleaning as the earlier studies: pre-2026 neutral
spreads skipped (lab/features.py), bad DraftKings opens blanked (strategy_replay.bad_open),
suspect 2015-23 consensus spreads dropped from spread bets (strategy_replay.suspect).

Pre-registered in lab/IDEAS.md ("Edge portfolio"). A rule SURVIVES when its pooled
walk-forward record beats 52.38% with one-sided binomial p < 0.05, at least 60% of its
test units are above 52.38%, and its last test unit (2027) is not below 50%.

    python -m lab.studies.edge_portfolio            # everything, writes lab/out/edge_portfolio*.csv
    python -m lab.studies.edge_portfolio --quick    # skip the portfolio
"""
import argparse
import math
import pickle
import re
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy import optimize, stats

from lab.features import OUT, table
from lab.studies import strategy_replay as sr
from quant import config as C
from quant.data import gamelog

BE = 110 / 210
SEASONS = [s for s in range(2015, 2028) if s not in (2024, 2025)]
BLOCKS = ["2026a", "2026b", "2026c", "2027a"]
POWER = {"ACC", "B10", "B12", "BE", "SEC", "P12", "Amer", "MWC"}  # "top 8 leagues" (pre-registered)
MIN_TRAIN = 150


# ------------------------------------------------------------------ data -----------

def _extras(season: int) -> dict:
    """Per game: each team's last-game pace minus its earlier average, and the last game's
    total minus its closing total. Built game by game in date order (no same-day leak)."""
    hist = defaultdict(list)
    out = {}
    for r in sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"])):
        poss = lambda s, o: r[f"{s}_fga"] - r[f"{s}_orb"] + r[f"{s}_to"] + 0.475 * r[f"{s}_fta"]
        p = (poss("h", "a") + poss("a", "h")) / 2
        tot = r["h_pts"] + r["a_pts"]
        ov = tot - r["close_total"] if r["close_total"] is not None else None
        f = {}
        for side, team in (("h", r["home"]), ("a", r["away"])):
            h = hist[team]
            if len(h) >= 4:
                f[f"{side}_last_pace_dev"] = h[-1][0] - np.mean([x[0] for x in h[:-1]])
                f[f"{side}_last_over"] = h[-1][1]
        out[r["game_id"]] = f
        for team in (r["home"], r["away"]):
            hist[team].append((p, ov))
    return out


def _prior_em(season: int) -> dict:
    p = sr.prior(season)
    return {t: v["adjoe"] - v["adjde"] for t, v in p.items()}


def frame(refresh: bool = False) -> pd.DataFrame:
    cache = OUT / "edge_portfolio_frame.pkl"
    if cache.exists() and not refresh:
        return pd.read_pickle(cache)
    df = pd.DataFrame(table())
    # bad DraftKings opens (about 1%: other side's number, or totals 8+ off)
    o, c = df["open_spread"], df["spread"]
    bad = ((c - o).abs() >= 7) | ((o * c < 0) & ((o + c).abs() <= 2) & (o.abs() >= 3))
    df.loc[bad, ["open_spread", "cover_open", "px_home_open", "px_away_open"]] = np.nan
    badt = (df["total"] - df["open_total"]).abs() >= 8
    df.loc[badt, ["open_total", "over_open", "px_over_open", "px_under_open"]] = np.nan
    # last-game pace / total
    ex = {}
    for s in SEASONS:
        ex.update(_extras(s))
    exf = pd.DataFrame.from_dict(ex, orient="index")
    exf.index.name = "game_id"
    df = df.merge(exf, left_on="game_id", right_index=True, how="left")
    # live-model replay: calibrated projections at open and close, our ratings and ranks
    rep = pd.DataFrame(sr.load(SEASONS, clean=False))
    rep["suspect"] = rep.apply(sr.suspect, axis=1)
    keep = ["game_id", "date", "m_open", "t_open", "m_close", "t_close", "raw_margin", "raw_total",
            "h_em", "a_em", "h_rank", "a_rank", "suspect"]
    rep = rep[keep].rename(columns={"h_em": "r_h_em", "a_em": "r_a_em"})  # features' h_em is the raw season margin
    df = df.merge(rep, on=["game_id", "date"], how="left")
    pri = {s: _prior_em(s) for s in SEASONS}
    df["h_prior_em"] = [pri[s].get(t) for s, t in zip(df["season"], df["home"])]
    df["a_prior_em"] = [pri[s].get(t) for s, t in zip(df["season"], df["away"])]
    df["lag"] = (df["r_h_em"] - df["h_prior_em"]) - (df["r_a_em"] - df["a_prior_em"])
    # pre-2026 suspect consensus spreads: no spread bets on them
    sus = (df["suspect"] == True) & (df["season"] < 2026)  # noqa: E712
    df.loc[sus, ["cover"]] = np.nan
    m = pd.to_datetime(df["date"]).dt.month
    df["block"] = np.where(df["season"] == 2026, np.where(m.isin([11, 12]), "2026a", np.where(m.isin([1, 2]), "2026b", "2026c")),
                           np.where(df["season"] == 2027, "2027a", df["season"].astype(str)))
    df["week"] = pd.to_datetime(df["date"]).dt.strftime("%G-%V")
    df["low_att"] = ~(df["c_home_conf"].isin(POWER) | df["c_away_conf"].isin(POWER))
    df.to_pickle(cache)
    return df


# ------------------------------------------------------------------ grading --------

def payout(price):
    price = np.where(np.isnan(price), -110.0, price)
    return np.where(price > 0, price / 100, 100 / -price)


def grade(df: pd.DataFrame, side: pd.Series, market: str, when: str) -> pd.DataFrame:
    """Bets where side != 0 (+1 home/over, -1 away/under) at `when`'s line and price."""
    m = side.fillna(0) != 0
    d, s = df[m], side[m].astype(float)
    if market == "spread":
        res = d["cover" if when == "close" else "cover_open"] * s
        sfx = "" if when == "close" else "_open"
        price = np.where(s > 0, d[f"px_home{sfx}"], d[f"px_away{sfx}"])
        clv = s * (d["open_spread"] - d["spread"]) if when == "open" else pd.Series(np.nan, index=d.index)
    else:
        res = d["over" if when == "close" else "over_open"] * s
        sfx = "" if when == "close" else "_open"
        price = np.where(s > 0, d[f"px_over{sfx}"], d[f"px_under{sfx}"])
        clv = s * (d["total"] - d["open_total"]) if when == "open" else pd.Series(np.nan, index=d.index)
    out = pd.DataFrame({"game_id": d["game_id"], "season": d["season"], "block": d["block"], "date": d["date"],
                        "week": d["week"], "side": s, "res": res, "price": price.astype(float), "clv": clv})
    out = out[out["res"].notna()]
    out["win"] = np.where(out["res"] > 0, 1.0, np.where(out["res"] < 0, 0.0, np.nan))
    out["profit"] = np.where(out["res"] > 0, payout(out["price"].to_numpy()), np.where(out["res"] < 0, -1.0, 0.0))
    return out


def record(b: pd.DataFrame) -> dict:
    w, n = int((b["win"] == 1).sum()), int(b["win"].notna().sum())
    p = stats.binomtest(w, n, BE, alternative="greater").pvalue if n else 1.0
    c = b["clv"].dropna()
    return {"n": n, "w": w, "l": n - w, "win": w / n if n else np.nan, "units": b["profit"].sum(),
            "roi": b["profit"].sum() / len(b) if len(b) else np.nan, "p": p,
            "clv": c.mean() if len(c) else np.nan, "clv_n": len(c)}


# ------------------------------------------------------------------ rules ----------
# A Rule turns (train, test) into a side Series on test: it may refit its threshold and
# side on train. Candidate = (name, fn(train, test) -> list of (label, side_on_train, side_on_test)).

def unit_col(when):
    return "season" if when == "close" else "block"


def units_for(when, market):
    if when == "open":
        return BLOCKS
    first = 2016 if market == "spread" else 2019  # totals barely exist before 2018
    return [s for s in SEASONS if s >= first]


def _pick(df_tr, cands, market, when, min_n=MIN_TRAIN):
    """Best (side series) candidate on train by win rate; returns (label, idx, train record)."""
    best = None
    for i, (lab, s_tr) in enumerate(cands):
        b = grade(df_tr, s_tr, market, when)
        r = record(b)
        if r["n"] >= min_n and (best is None or r["win"] > best[2]["win"]):
            best = (lab, i, r)
    return best


def walk(df: pd.DataFrame, name: str, market: str, when: str, make, gate: bool = False, min_n=MIN_TRAIN):
    """make(train, test) -> list of (label, side_train, side_test). For each test unit choose
    the best label on train (optionally only if train beats break-even), grade it on test."""
    uc = unit_col(when)
    order = SEASONS if when == "close" else BLOCKS
    key = (lambda u: order.index(u)) if when == "open" else (lambda u: u)
    bets, picks = [], []
    for u in units_for(when, market):
        if when == "open":
            tr = df[df["block"].isin(BLOCKS[:BLOCKS.index(u)])]
        else:
            tr = df[df["season"] < u]
        te = df[df[uc] == (u if when == "open" else u)]
        if when == "open" and u == BLOCKS[0]:
            continue
        cands = make(tr, te)
        best = _pick(tr, [(l, a) for l, a, _ in cands], market, when, min_n)
        if best is None:
            continue
        lab, i, rtr = best
        if gate and rtr["win"] <= BE:
            picks.append((u, lab, rtr, None))
            continue
        b = grade(te, cands[i][2], market, when)
        b["rule"] = name
        bets.append(b)
        picks.append((u, lab, rtr, record(b)))
    return (pd.concat(bets) if bets else pd.DataFrame()), picks


def summarize(name, market, when, bets, picks, family=""):
    if bets is None or bets.empty:
        return {"rule": name, "family": family, "market": market, "when": when, "n": 0}
    r = record(bets)
    by = {u: record(g) for u, g in bets.groupby(unit_col(when))}
    above = sum(by[u]["win"] > BE for u in by if by[u]["n"] > 0)
    last = by.get(2027 if when == "close" else "2027a")
    oo = oos_units(name, when)
    ob = bets if oo is None else bets[bets[unit_col(when)].isin(oo)]
    ro = record(ob) if len(ob) else {"n": 0, "w": 0, "l": 0, "win": np.nan, "roi": np.nan, "p": np.nan}
    return {"rule": name, "family": family, "market": market, "when": when, "n": r["n"], "w": r["w"], "l": r["l"],
            "oos": "all" if oo is None else ",".join(map(str, sorted(oo))), "oos_n": ro["n"], "oos_win": ro["win"],
            "oos_roi": ro["roi"], "oos_p": ro["p"],
            "win": r["win"], "units": r["units"], "roi": r["roi"], "p": r["p"], "clv": r["clv"],
            "units_tested": len(by), "units_above": above, "share_above": above / len(by) if by else np.nan,
            "last_win": last["win"] if last else np.nan, "last_n": last["n"] if last else 0,
            "seasons": " ".join(f"{u}:{by[u]['w']}-{by[u]['l']}" for u in by),
            "choices": "; ".join(f"{p[0]}={p[1]}" for p in picks)}


def oos_units(name: str, when: str):
    """Units after the window a lead was defined on (None = every unit: pre-registered here,
    or not a selected rule). Board leads were picked on 2015-23 (close) or 2026 (open)."""
    if name.startswith(("F", "#12")):
        return None
    if name.startswith("sit-ats-skid"):
        return {2023, 2026, 2027}
    if when == "open":
        return {"2027a"}
    return {2027} if name.startswith("strat-") else {2026, 2027}


def survives(s: dict) -> bool:
    return (s.get("n", 0) > 0 and s["p"] < 0.05 and s["share_above"] >= 0.6
            and not (s["last_n"] and s["last_win"] < 0.5))


# --- rule builders

def sides(mask_tr, mask_te, labels=("home", "away")):
    """Both sides of a fixed mask: +1 and -1."""
    one = lambda m, v: pd.Series(np.where(m, v, 0), index=m.index)
    return [(labels[0], one(mask_tr, 1), one(mask_te, 1)), (labels[1], one(mask_tr, -1), one(mask_te, -1))]


def fixed_mask(fn, labels=("home", "away")):
    return lambda tr, te: sides(fn(tr).fillna(False).astype(bool), fn(te).fillna(False).astype(bool), labels)


def fixed_side(fn):
    """fn(df) -> side series (+1/-1/0) with a pre-stated direction; walk-forward may still
    pick 'as stated' or 'reversed' from train."""
    def make(tr, te):
        a, b = fn(tr).fillna(0), fn(te).fillna(0)
        return [("as stated", a, b), ("reversed", -a, -b)]
    return make


def quantile_rule(xfn, q=0.2, labels=("home", "away"), restrict=None):
    """Top or bottom q of x (threshold from train) -> either side; four candidates."""
    def make(tr, te):
        xtr, xte = xfn(tr, tr), xfn(te, tr)
        if restrict is not None:
            xtr, xte = xtr.where(restrict(tr)), xte.where(restrict(te))
        lo, hi = np.nanquantile(xtr, q), np.nanquantile(xtr, 1 - q)
        out = []
        for tail, mtr, mte in (("lo", xtr <= lo, xte <= lo), ("hi", xtr >= hi, xte >= hi)):
            for lab, a, b in sides(mtr.fillna(False), mte.fillna(False), labels):
                out.append((f"{tail}{lo if tail == 'lo' else hi:.3g}->{lab}", a, b))
        return out
    return make


def col(name):
    return lambda d, tr=None: d[name].astype(float)


def zprod(f1, f2):
    def x(d, tr):
        z = lambda f: (d[f] - tr[f].mean()) / tr[f].std()
        return z(f1) * z(f2)
    return x


def blend(weights):
    def x(d, tr):
        return sum(w * (d[f] - tr[f].mean()) / tr[f].std() for f, w in weights)
    return x


# ------------------------------------------------------------------ the leads ------

def leads(board: list[dict]) -> list[tuple]:
    """(name, family, market, when, make) for every board row plus the #12/#25 leads."""
    out = []
    for r in board:
        code, market, when = r.get("code"), r["market"], r["line"]
        if not code:
            continue
        lab = ("home", "away") if market == "spread" else ("over", "under")
        body, _, side = code.rpartition(" -> bet ")
        sgn = 1 if side in ("home", "over") else -1
        m = re.fullmatch(r"(c_\w+) = (.+)", body)
        if m:
            f, lvl = m.groups()
            fn = lambda d, f=f, lvl=lvl: d[f] == lvl
            out.append((r["id"], "board", market, when, fixed_mask(fn, lab)))
            out.append((r["id"] + " [wf-side]", "board", market, when, fixed_mask(fn, lab)))
            continue
        m = re.fullmatch(r"(\S+) (<=|>=) (\S+)", body)
        if m:
            f, op, thr = m.group(1), m.group(2), float(m.group(3))
            if "*" in f:
                xf = zprod(*f.split("*"))
                q = 0.2
            else:
                xf = col(f)
            fn = (lambda d, xf=xf, op=op, thr=thr, tr=None: (xf(d, d) <= thr) if op == "<=" else (xf(d, d) >= thr))
            # fixed threshold as published (the product's z uses the tested data: descriptive)
            out.append((r["id"] + " [fixed]", "board", market, when,
                        fixed_side(lambda d, fn=fn, sgn=sgn: pd.Series(np.where(fn(d), sgn, 0), index=d.index))))
            # honest refit: 20% tail and side from earlier units only
            out.append((r["id"] + " [wf-refit]", "board", market, when, quantile_rule(xf, 0.2, lab)))
            continue
        m = re.fullmatch(r"(.+) \[(bottom|top) 20%\]", body)
        if m:
            w = [(t.split("*")[1], float(t.split("*")[0])) for t in m.group(1).split(" + ")]
            out.append((r["id"] + " [wf-refit]", "board", market, when, quantile_rule(blend(w), 0.2, lab)))
    S = lambda d, v: pd.Series(v, index=d.index)
    # curated situations / strategy rows
    out += [
        ("sit-neutral-fav-fade-open", "board", "spread", "open",
         fixed_side(lambda d: S(d, np.where(d["neutral"] == 1, np.sign(d["open_spread"]), 0)))),
        ("sit-neutral-fav-fade-open Nov-Dec", "board", "spread", "open",
         fixed_side(lambda d: S(d, np.where((d["neutral"] == 1) & d["month"].isin([11, 12]), np.sign(d["open_spread"]), 0)))),
        ("sit-ats-skid-4", "board", "spread", "close",
         fixed_side(lambda d: S(d, (d["h_ats_streak"] <= -4).astype(int) - (d["a_ats_streak"] <= -4).astype(int)))),
        ("sit-ats-skid-4-dog", "board", "spread", "close",
         fixed_side(lambda d: S(d, ((d["h_ats_streak"] <= -4) & (d["spread"] > 0)).astype(int)
                                - ((d["a_ats_streak"] <= -4) & (d["spread"] < 0)).astype(int)))),
        ("sit-lopsided-open-juice", "board", "spread", "open",
         fixed_side(lambda d: S(d, np.where((d["px_home_open"] <= -120) & (d["px_away_open"] >= -105), 1,
                                            np.where((d["px_away_open"] <= -120) & (d["px_home_open"] >= -105), -1, 0))))),
        ("strat-model-under-open-3", "board", "total", "open",
         fixed_side(lambda d: S(d, np.where(d["t_open"] - d["open_total"] <= -3, -1, 0)))),
        ("strat-model-total-open-3 (both sides)", "board", "total", "open",
         fixed_side(lambda d: S(d, np.where((d["t_open"] - d["open_total"]).abs() >= 3, np.sign(d["t_open"] - d["open_total"]), 0)))),
        ("strat-shade-agree-spread", "board", "spread", "close",
         fixed_side(lambda d: _shade(d, "spread", "close", 2, -115))),
        ("strat-shade-agree-total-open", "board", "total", "open",
         fixed_side(lambda d: _shade(d, "total", "open", 3, -112))),
        ("strat-dk-dog-10-open", "board", "spread", "open",
         fixed_side(lambda d: S(d, np.where(d["open_spread"] >= 10, 1, np.where(d["open_spread"] <= -10, -1, 0))))),
        ("hunt-ats-contrarian |d_cover_avg|>=3.7", "board", "spread", "close",
         fixed_side(lambda d: S(d, np.where(d["d_cover_avg"].abs() >= 3.7, -np.sign(d["d_cover_avg"]), 0)))),
        ("hunt-ats-contrarian at the open", "board", "spread", "open",
         fixed_side(lambda d: S(d, np.where(d["d_cover_avg"].abs() >= 3.7, -np.sign(d["d_cover_avg"]), 0)))),
        ("#12 model side at the close, gap 3+", "board", "spread", "close",
         fixed_side(lambda d: S(d, np.where((d["m_close"] + d["spread"]).abs() >= 3, np.sign(d["m_close"] + d["spread"]), 0)))),
        ("#12 model side at the open, gap 3+", "board", "spread", "open",
         fixed_side(lambda d: S(d, np.where((d["m_open"] + d["open_spread"]).abs() >= 3, np.sign(d["m_open"] + d["open_spread"]), 0)))),
    ]
    return out


def _shade(d, market, when, gap, px):
    sfx = "" if when == "close" else "_open"
    if market == "spread":
        e = d[f"m_{when}"] + d["spread" if when == "close" else "open_spread"]
        s = np.sign(e)
        price = np.where(s > 0, d[f"px_home{sfx}"], d[f"px_away{sfx}"])
    else:
        e = d[f"t_{when}"] - d["total" if when == "close" else "open_total"]
        s = np.sign(e)
        price = np.where(s > 0, d[f"px_over{sfx}"], d[f"px_under{sfx}"])
    return pd.Series(np.where((e.abs() >= gap) & (price <= px), s, 0), index=d.index)


# ------------------------------------------------------------------ the families ---

def families(df) -> list[tuple]:
    S = lambda d, v: pd.Series(v, index=d.index)
    tot = ("over", "under")
    out = []
    # F1 low-attention conference totals: every conference's games / home / road, side and
    # inclusion chosen on earlier seasons (union of every level that passes the train gate)
    out.append(("F1 conference totals (union, wf-selected)", "F1", "total", "close", "conf_union"))
    for conf in ("Metro", "NEC", "Sum", "BSth"):
        out.append((f"F1 {conf} conference games", "F1", "total", "close",
                    fixed_mask(lambda d, c=conf: d["c_conf_pair"] == c, tot)))
    out.append(("F1 model total side, low-attention games, gap 3+", "F1", "total", "close",
                fixed_side(lambda d: S(d, np.where(d["low_att"] & ((d["t_close"] - d["total"]).abs() >= 3),
                                                    np.sign(d["t_close"] - d["total"]), 0)))))
    out.append(("F1 model total side, power-league games, gap 3+", "F1", "total", "close",
                fixed_side(lambda d: S(d, np.where(~d["low_att"] & ((d["t_close"] - d["total"]).abs() >= 3),
                                                    np.sign(d["t_close"] - d["total"]), 0)))))
    out.append(("F1 total vs scoring averages, low-attention", "F1", "total", "close",
                quantile_rule(col("total_vs_avgs"), 0.2, tot, restrict=lambda d: d["low_att"])))
    # F2 stale opener in low-liquidity games
    for grp, cond in (("both teams outside our top 100", lambda d: (d["h_rank"] > 100) & (d["a_rank"] > 100)),
                      ("at least one top-100 team", lambda d: (d["h_rank"] <= 100) | (d["a_rank"] <= 100))):
        out.append((f"F2 model spread side at the open, gap 3+, {grp}", "F2", "spread", "open",
                    fixed_side(lambda d, cond=cond: S(d, np.where(cond(d) & ((d["m_open"] + d["open_spread"]).abs() >= 3),
                                                                  np.sign(d["m_open"] + d["open_spread"]), 0)))))
        out.append((f"F2 model total side at the open, gap 3+, {grp}", "F2", "total", "open",
                    fixed_side(lambda d, cond=cond: S(d, np.where(cond(d) & ((d["t_open"] - d["open_total"]).abs() >= 3),
                                                                  np.sign(d["t_open"] - d["open_total"]), 0)))))
    # F3 early-season prior lag (Nov-Dec): back the side whose rating rose above its prior
    early = lambda d: d["month"].isin([11, 12])
    out.append(("F3 prior lag, Nov-Dec, close (wf tail+side)", "F3", "spread", "close",
                quantile_rule(col("lag"), 0.2, restrict=early)))
    out.append(("F3 prior lag, Nov-Dec, open (wf tail+side)", "F3", "spread", "open",
                quantile_rule(col("lag"), 0.2, restrict=early)))
    out.append(("F3 back the riser, |lag| >= 6, Nov-Dec, close", "F3", "spread", "close",
                fixed_side(lambda d: S(d, np.where(early(d) & (d["lag"].abs() >= 6), np.sign(d["lag"]), 0)))))
    out.append(("F3 back the riser, |lag| >= 6, Nov-Dec, open", "F3", "spread", "open",
                fixed_side(lambda d: S(d, np.where(early(d) & (d["lag"].abs() >= 6), np.sign(d["lag"]), 0)))))
    # F4 luck
    for f in ("d_luck_pts_d", "d_def_3p_luck", "d_ft_luck_d", "d_tp_o", "d_tp_hot", "d_pyth_luck", "d_close_wins", "d_to_d"):
        out.append((f"F4 {f} (wf tail+side)", "F4", "spread", "close", quantile_rule(col(f), 0.2)))
    out.append(("F4 fade the luckier defense, |d_luck_pts_d| >= 3", "F4", "spread", "close",
                fixed_side(lambda d: S(d, np.where(d["d_luck_pts_d"].abs() >= 3, -np.sign(d["d_luck_pts_d"]), 0)))))
    for f in ("s_luck_pts_d", "s_def_3p_luck", "s_tp_hot"):
        out.append((f"F4 {f} (wf tail+side)", "F4", "total", "close", quantile_rule(col(f), 0.2, tot)))
    out.append(("F4 d_luck_pts_d at the open", "F4", "spread", "open", quantile_rule(col("d_luck_pts_d"), 0.2)))
    out.append(("F4 s_luck_pts_d at the open", "F4", "total", "open", quantile_rule(col("s_luck_pts_d"), 0.2, tot)))
    # F5 big home underdogs, k chosen walk-forward
    def homedog(tr, te, when="close"):
        sp = "spread" if when == "close" else "open_spread"
        o = []
        for k in (7, 10, 12, 15):
            for lab, a, b in sides((tr[sp] >= k) & (tr["neutral"] == 0), (te[sp] >= k) & (te["neutral"] == 0)):
                o.append((f"{k}+->{lab}", a, b))
        return o
    out.append(("F5 home dog of k+ (k, side wf)", "F5", "spread", "close", homedog))
    out.append(("F5 home dog of k+ at the open", "F5", "spread", "open", lambda tr, te: homedog(tr, te, "open")))
    out.append(("F5 home dog of 12+ (fixed)", "F5", "spread", "close",
                fixed_side(lambda d: S(d, np.where((d["spread"] >= 12) & (d["neutral"] == 0), 1, 0)))))
    # F6 totals after extreme pace
    out.append(("F6 both teams' last game 6+ poss above their pace -> under", "F6", "total", "close",
                fixed_side(lambda d: S(d, np.where((d["h_last_pace_dev"] >= 6) & (d["a_last_pace_dev"] >= 6), -1, 0)))))
    out.append(("F6 sum of last-game pace deviations (wf tail+side)", "F6", "total", "close",
                quantile_rule(lambda d, tr: d["h_last_pace_dev"] + d["a_last_pace_dev"], 0.2, tot)))
    out.append(("F6 both teams' last game went 15+ over -> under", "F6", "total", "close",
                fixed_side(lambda d: S(d, np.where((d["h_last_over"] >= 15) & (d["a_last_over"] >= 15), -1, 0)))))
    out.append(("F6 sum of last-game over margins (wf tail+side)", "F6", "total", "close",
                quantile_rule(lambda d, tr: d["h_last_over"] + d["a_last_over"], 0.2, tot)))
    out.append(("F6 sum of last-game pace deviations at the open", "F6", "total", "open",
                quantile_rule(lambda d, tr: d["h_last_pace_dev"] + d["a_last_pace_dev"], 0.2, tot)))
    # F7 last-5 vs season form
    for f in ("d_form5_em", "h_form5_em", "a_form5_em"):
        out.append((f"F7 {f} (wf tail+side)", "F7", "spread", "close", quantile_rule(col(f), 0.2)))
        out.append((f"F7 {f} at the open", "F7", "spread", "open", quantile_rule(col(f), 0.2)))
    return out


def conf_union(df):
    """F1 union: every conference level × side whose earlier-season record passes the gate
    (train win > 52.38%, n >= 150, one-sided p vs 50% < 0.10). One bet per game; conflicts skip."""
    confs = sorted(set(df["c_home_conf"].dropna()) | set(df["c_away_conf"].dropna()))
    levels = [(f, c) for f in ("c_conf_pair", "c_home_conf", "c_away_conf") for c in confs]
    bets, picks = [], []
    for u in units_for("close", "total"):
        tr, te = df[df["season"] < u], df[df["season"] == u]
        vote = pd.Series(0.0, index=te.index)
        chosen = []
        for f, c in levels:
            for sgn in (1, -1):
                b = grade(tr, pd.Series(np.where(tr[f] == c, sgn, 0), index=tr.index), "total", "close")
                r = record(b)
                if r["n"] >= MIN_TRAIN and r["win"] > BE and stats.binomtest(r["w"], r["n"], 0.5, alternative="greater").pvalue < 0.10:
                    chosen.append(f"{f}={c}:{'over' if sgn > 0 else 'under'}")
                    vote += np.where(te[f] == c, sgn, 0)
        side = np.sign(vote)
        b = grade(te, pd.Series(side, index=te.index), "total", "close")
        b["rule"] = "F1 union"
        bets.append(b)
        picks.append((u, ",".join(chosen), None, record(b)))
    return pd.concat(bets), picks


def wf_scan(df, market, when, K=10, min_n=300, q=0.2):
    """The outlier scan re-derived inside every training window: every numeric feature's top or
    bottom 20% x either side, ranked by train z vs 50% (n >= min_n, train win > 52.38%); the top K
    are bet together on the test unit (one bet per game, conflicts skip). Includes the placebos."""
    from lab.features import FEATURES
    from lab.scan import CLOSE_DERIVED
    feats = [f for f in FEATURES if f in df.columns and not (when == "open" and f in CLOSE_DERIVED)
             and f not in ("spread_move", "total_move", "abs_move_spread", "abs_move_total")]
    tgt = {"spread": {"close": "cover", "open": "cover_open"}, "total": {"close": "over", "open": "over_open"}}[market][when]
    uc = unit_col(when)
    bets, chosen = [], {}
    for u in units_for(when, market):
        if when == "open":
            if u == BLOCKS[0]:
                continue
            tr = df[df["block"].isin(BLOCKS[:BLOCKS.index(u)])]
        else:
            tr = df[df["season"] < u]
        te = df[df[uc] == u]
        y = tr[tgt].to_numpy()
        okr = ~np.isnan(y) & (y != 0)
        cand = []
        for f in feats:
            x = tr[f].to_numpy(dtype=float)
            if np.isnan(x).all():
                continue
            lo, hi = np.nanquantile(x, q), np.nanquantile(x, 1 - q)
            if lo == hi:
                continue
            for tail, m in (("lo", x <= lo), ("hi", x >= hi)):
                mm = m & okr
                n = int(mm.sum())
                if n < min_n:
                    continue
                w1 = int((y[mm] > 0).sum())
                for sgn, w in ((1, w1), (-1, n - w1)):
                    if w / n > BE:
                        cand.append(((w - n / 2) / math.sqrt(n / 4), f, tail, lo if tail == "lo" else hi, sgn))
        cand.sort(reverse=True)
        top = cand[:K]
        chosen[u] = [(f, t, round(th, 3), sg) for _, f, t, th, sg in top]
        vote = pd.Series(0.0, index=te.index)
        for _, f, tail, th, sgn in top:
            x = te[f].astype(float)
            vote += np.where((x <= th) if tail == "lo" else (x >= th), sgn, 0)
        b = grade(te, pd.Series(np.sign(vote), index=te.index), market, when)
        b["rule"] = f"wf-scan top{K}"
        bets.append(b)
    return (pd.concat(bets) if bets else pd.DataFrame()), chosen


# ------------------------------------------------------------------ portfolio ------

def _l2_logit(X, y, lam):
    def f(w):
        z = X @ w
        return np.sum(np.logaddexp(0, z) - y * z) + lam * np.sum(w[1:] ** 2)
    def g(w):
        p = 1 / (1 + np.exp(-(X @ w)))
        gr = X.T @ (p - y)
        gr[1:] += 2 * lam * w[1:]
        return gr
    return optimize.minimize(f, np.zeros(X.shape[1]), jac=g, method="L-BFGS-B").x


def stack(df, signals: dict, market: str, when: str, lam=50.0, thr=0.55):
    """L2 logistic on every rule's signed signal (+1 home/over, -1, 0), fit on earlier units,
    bet the side with predicted win probability >= thr. Target: home covers / over."""
    tgt = {"spread": {"close": "cover", "open": "cover_open"}, "total": {"close": "over", "open": "over_open"}}[market][when]
    names = sorted(signals)
    X_all = np.column_stack([np.ones(len(df))] + [signals[n].reindex(df.index).fillna(0).to_numpy() for n in names])
    y_all = (df[tgt] > 0).astype(float).to_numpy()
    ok = df[tgt].notna().to_numpy() & (df[tgt] != 0).to_numpy()
    uc = unit_col(when)
    bets, coefs = [], {}
    for u in units_for(when, market):
        if when == "open":
            if u == BLOCKS[0]:
                continue
            trm = df["block"].isin(BLOCKS[:BLOCKS.index(u)]).to_numpy()
        else:
            trm = (df["season"] < u).to_numpy()
        tem = (df[uc] == u).to_numpy()
        tri = trm & ok
        if tri.sum() < 500:
            continue
        w = _l2_logit(X_all[tri], y_all[tri], lam)
        coefs[u] = dict(zip(["const"] + names, np.round(w, 3)))
        p = 1 / (1 + np.exp(-(X_all[tem] @ w)))
        side = np.where(p >= thr, 1, np.where(1 - p >= thr, -1, 0))
        te = df[tem]
        b = grade(te, pd.Series(side, index=te.index), market, when)
        b["rule"] = "stack"
        bets.append(b)
    return (pd.concat(bets) if bets else pd.DataFrame()), coefs


def union(results: dict, df, names, market, when, cap_per_day=3):
    """Portfolio union: in each test unit, include a rule only if its walk-forward record over
    EARLIER units beat 52.38% (its own out-of-sample history; first unit: rule's train choice
    had to beat it). At most cap_per_day bets per rule per day; one bet per game; conflicts skip."""
    allb = pd.concat([results[n].assign(rule=n) for n in names if n in results and not results[n].empty])
    if allb.empty:
        return allb
    uc = unit_col(when)
    order = SEASONS if when == "close" else BLOCKS
    out = []
    for u in sorted(allb[uc].unique(), key=lambda x: order.index(x) if when == "open" else x):
        prev = allb[allb[uc].map(lambda x: order.index(x) if when == "open" else x) < (order.index(u) if when == "open" else u)]
        live = [n for n in names if n in set(allb["rule"]) and (
            (lambda r: r["n"] >= 50 and r["win"] > BE)(record(prev[prev["rule"] == n])) if len(prev[prev["rule"] == n]) else False)]
        cur = allb[(allb[uc] == u) & allb["rule"].isin(live)]
        cur = cur.sort_values(["date", "rule"]).groupby(["date", "rule"]).head(cap_per_day)
        g = cur.groupby("game_id")["side"].agg(lambda s: np.sign(s.sum()))
        cur = cur[cur["game_id"].map(g) == cur["side"]].drop_duplicates("game_id")
        cur = cur.assign(live=",".join(live))
        out.append(cur)
    return pd.concat(out) if out else pd.DataFrame()


def money(b: pd.DataFrame) -> dict:
    if b.empty:
        return {"n": 0}
    b = b.sort_values("date")
    r = record(b)
    cum = b["profit"].cumsum()
    dd = (cum.cummax() - cum).max()
    weeks = b["week"].nunique()
    return {**r, "max_dd": dd, "bets_per_week": len(b) / weeks if weeks else np.nan, "weeks": weeks}


def shadow_portfolios(df):
    """Fixed-rule portfolios at DraftKings prices, 2026 and 2027, one bet per game and market
    (first rule in list order wins; a conflicting side skips the game). A = the shadow book's
    candidates + dk-dog-10; B = A plus the close-line watch rules picked off the board."""
    S = lambda v: pd.Series(v, index=df.index)
    nov_dec = df["month"].isin([11, 12])
    rules = {
        "neutral-dog-open": ("spread", "open", S(np.where((df["neutral"] == 1) & nov_dec, np.sign(df["open_spread"]), 0))),
        "model-under-open-3": ("total", "open", S(np.where(df["t_open"] - df["open_total"] <= -3, -1, 0))),
        "shade-agree-total-open": ("total", "open", _shade(df, "total", "open", 3, -112)),
        "dk-dog-10-open": ("spread", "open", S(np.where(df["open_spread"] >= 10, 1, np.where(df["open_spread"] <= -10, -1, 0)))),
        "nec-road-under": ("total", "close", S(np.where(df["c_away_conf"] == "NEC", -1, 0))),
        "maac-conf-under": ("total", "close", S(np.where(df["c_conf_pair"] == "Metro", -1, 0))),
        "home-dog-12": ("spread", "close", S(np.where((df["spread"] >= 12) & (df["neutral"] == 0), 1, 0))),
        "bigsouth-home-over": ("total", "close", S(np.where(df["c_home_conf"] == "BSth", 1, 0))),
    }
    A = ["neutral-dog-open", "model-under-open-3", "shade-agree-total-open", "dk-dog-10-open"]
    out = {}
    dk = df[df["season"] >= 2026]
    for name, keep in (("A: shadow candidates + dk-dog-10", A), ("B: A + close-line watch rules", list(rules))):
        bets = []
        for market in ("spread", "total"):
            taken = set()
            for r in keep:
                mk, when, side = rules[r]
                if mk != market:
                    continue
                b = grade(dk, side.reindex(dk.index), market, when)
                b = b[~b["game_id"].isin(taken)]
                taken |= set(b["game_id"])
                bets.append(b.assign(rule=r, market=market))
        out[name] = pd.concat(bets)
    return out


# ------------------------------------------------------------------ main -----------

def run(quick=False):
    import json
    df = frame()
    board = json.loads((C.ROOT / "quant" / "research" / "outliers.json").read_text())["rows"] \
        if hasattr(C, "ROOT") else json.load(open("quant/research/outliers.json"))["rows"]
    rules = leads(board) + families(df)
    summ, results, picks_all = [], {}, {}
    for name, fam, market, when, make in rules:
        if make == "conf_union":
            bets, picks = conf_union(df)
        else:
            bets, picks = walk(df, name, market, when, make)
        results[name] = bets
        picks_all[name] = picks
        s = summarize(name, market, when, bets, picks, fam)
        summ.append(s)
    S = pd.DataFrame(summ)
    from statsmodels.stats.multitest import multipletests
    okp = S["n"] > 0
    S.loc[okp, "q"] = multipletests(S.loc[okp, "p"], method="fdr_bh")[1]
    S["survives"] = [survives(s) for s in summ]
    S.to_csv(OUT / "edge_portfolio_rules.csv", index=False)
    pickle.dump({"results": results, "picks": picks_all}, open(OUT / "edge_portfolio_bets.pkl", "wb"))
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 70)
    cols = ["rule", "market", "when", "n", "win", "roi", "units", "p", "q", "clv", "units_tested", "units_above", "last_win", "last_n", "survives"]
    print(S[cols].sort_values("p").to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    if quick:
        return S
    # portfolio
    port = {}
    for market in ("spread", "total"):
        for when in ("close", "open"):
            names = [s["rule"] for s in summ if s["market"] == market and s["when"] == when and s.get("n", 0) > 0
                     and "[fixed]" not in s["rule"]]
            ub = union(results, df, names, market, when)
            port[("union", market, when)] = ub
            # stack: signals = each rule's fixed-direction side (as stated), from the full rule list
            sig = {}
            for name, fam, mk, wh, make in rules:
                if mk != market or wh != when or make == "conf_union" or "[wf" in name:
                    continue
                try:
                    c = make(df, df)
                except Exception:
                    continue
                if len(c) == 2:  # fixed rules: the stated side, or the +1 side of a mask
                    sig[name] = c[0][2]
            sb, coefs = stack(df, sig, market, when)
            port[("stack", market, when)] = sb
            port[("coefs", market, when)] = coefs
    for k, b in shadow_portfolios(df).items():
        port[("fixed", k, "")] = b
    pickle.dump(port, open(OUT / "edge_portfolio_port.pkl", "wb"))
    for k, b in port.items():
        if k[0] == "coefs" or b is None or b.empty:
            continue
        m = money(b)
        uc = unit_col(k[2]) if k[0] != "fixed" else "season"
        per = " ".join(f"{u}:{int((g['win'] == 1).sum())}-{int((g['win'] == 0).sum())}" for u, g in b.groupby(uc))
        print(f"{k}: n={m['n']} {m['w']}-{m['l']} win {m['win']:.1%} units {m['units']:+.1f} ROI {m['roi']:+.1%} "
              f"p {m['p']:.3f} maxDD {m['max_dd']:.1f} bets/wk {m['bets_per_week']:.1f} CLV {m['clv']:+.2f}\n   {per}")
    return S


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    if a.refresh:
        frame(refresh=True)
    run(a.quick)
