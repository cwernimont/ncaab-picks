"""Pre-game features for every game with a line: the research table everything else uses.

One row per game. Each team's numbers are what was knowable BEFORE tip (built only
from that team's earlier games that season), so nothing leaks from the result.
Targets compare the final score with the book's lines:

  cover      = home margin + close spread   (>0: home covered the close; <0: away did)
  cover_open = home margin + open spread
  over       = total points - close total   (>0: over)
  over_open  = total points - open total

    from lab.features import table
    rows = table(range(2015, 2028))      # list of dicts, cached in lab/out/features.pkl

Feature names: h_<stat> / a_<stat> per side, d_<stat> = home minus away, and
game-level ones (spread, total, moves, calendar). `FEATURES` lists them all.
"""
import math
import pickle
import statistics as st
from collections import defaultdict
from datetime import date
from pathlib import Path

from lab import lines
from quant import config as C
from quant.data import gamelog

OUT = Path(__file__).parent / "out"

# Per-team season-to-date stats (built from totals, so they're per-possession / rates).
TEAM_STATS = [
    "g", "rest", "g7", "streak", "ats_streak", "ats_rate", "ou_rate", "last_margin", "last_ot",
    "last_blowout", "form", "margin", "margin_sd", "oe", "de", "em", "pace", "efg_o", "efg_d",
    "to_o", "to_d", "orb_o", "orb_d", "ftr_o", "ftr_d", "tpr_o", "tpr_d", "tp_o", "tp_d", "ft_o",
    "ft_d", "ast_o", "ast_d", "tp_sd", "close_wins", "pyth_luck", "stl", "blk", "pf", "tech",
    "fbp", "paint", "pts_off_to", "lead", "ot_games", "home_share", "cover_avg", "over_avg",
    "trend_em", "def_3p_luck",
    # the odd ones: rates from the box-score extras, luck, collapse, chaos, schedule shape
    "stl_rate", "blk_rate", "pf_rate", "fouls_drawn", "drawn_per_stl", "opp_tech", "paint_share",
    "paint_share_d", "fbp_share", "pto_share", "collapse", "blown_leads", "ft_luck_d", "luck_pts_d",
    "tp_hot", "chaos", "last_cover", "cover3", "cover_sd", "last_upset", "road_trip", "home_stand",
    "blowout_share", "venue_split", "pace_sd", "form5_em", "g14", "ppg", "oppg", "lead_ratio",
    "tech_games", "ot_rate",
]
GAME_STATS = ["spread", "total", "abs_spread", "home_fav", "spread_move", "total_move",
              "neutral", "conf_game", "month", "weekday", "season_day", "open_spread", "open_total",
              # market shape: vig skew, half points, implied team totals vs what they score
              "skew_spread", "skew_total", "open_skew_spread", "open_skew_total", "spread_half",
              "total_half", "total_per_poss", "h_imp_vs_ppg", "a_imp_vs_ppg", "total_vs_avgs",
              "spread_vs_margins", "abs_move_spread", "abs_move_total",
              # matchups (one side's habit against the other's)
              "x_paint_blk_h", "x_paint_blk_a", "x_paint_blk", "x_tpr", "x_ftr", "x_orb", "x_to",
              "x_pace_density", "abs_d_pace", "x_chaos", "x_luck",
              # rematch / revenge
              "rematch", "prev_margin", "prev_cover",
              # placebos: should be pure noise, they calibrate how often noise "holds"
              "pl_name_len", "pl_id_mod7", "pl_alpha", "pl_hash"]
SUM_STATS = ["pace", "tpr_o", "tpr_d", "ftr_o", "ftr_d", "pf", "tech", "fbp", "paint", "oe", "de",
             "over_avg", "ou_rate", "tp_sd", "chaos", "stl", "blk", "ft_o", "tp_o", "to_o", "orb_o",
             "pace_sd", "def_3p_luck", "luck_pts_d", "tp_hot", "g7", "rest", "collapse", "ppg", "oppg",
             "margin_sd", "efg_o", "efg_d", "fouls_drawn", "ot_rate"]
FEATURES = (GAME_STATS + [f"h_{s}" for s in TEAM_STATS] + [f"a_{s}" for s in TEAM_STATS]
            + [f"d_{s}" for s in TEAM_STATS] + [f"s_{s}" for s in SUM_STATS])
# Categorical features, scanned level by level (lab.scan): conference, calendar, combos.
CATEGORIES = ["c_home_conf", "c_away_conf", "c_weekday", "c_month", "c_month_conf", "c_weekday_month",
              "c_conf_pair", "c_spread_bucket", "c_total_bucket"]
TARGETS = ["cover", "cover_open", "over", "over_open"]


def _poss(r, s):
    return r[f"{s}_fga"] - r[f"{s}_orb"] + r[f"{s}_to"] + 0.475 * r[f"{s}_fta"]


class Team:
    """Running state for one team within a season."""

    def __init__(self):
        self.games = []  # dicts from this team's side, oldest first
        self.tot = defaultdict(float)

    def add(self, g: dict) -> None:
        self.games.append(g)
        for k, v in g["box"].items():
            if v is not None:
                self.tot[k] += v
                self.tot["n_" + k] += 1

    def stats(self, today: date) -> dict:
        gs = self.games
        if len(gs) < 3:
            return {}
        t = self.tot
        poss = t["poss"]
        pct = lambda a, b: 100 * a / b if b else None
        margins = [g["margin"] for g in gs]
        last = gs[-1]
        streak = 0
        for g in reversed(gs):
            w = 1 if g["margin"] > 0 else -1
            if streak == 0 or (streak > 0) == (w > 0):
                streak += w
            else:
                break
        covers = [g["cover"] for g in gs if g["cover"] is not None]
        ats_streak = 0
        for c in reversed(covers):
            w = 1 if c > 0 else -1 if c < 0 else 0
            if w == 0:
                break
            if ats_streak == 0 or (ats_streak > 0) == (w > 0):
                ats_streak += w
            else:
                break
        overs = [g["over"] for g in gs if g["over"] is not None]
        close = [g for g in gs if abs(g["margin"]) <= 5]
        wins = sum(m > 0 for m in margins)
        avg_m = st.mean(margins)
        pyth = 1 / (1 + math.exp(-avg_m / 7))  # rough expected win share from average margin
        tp_pcts = [100 * g["box"]["tpm"] / g["box"]["tpa"] for g in gs if g["box"]["tpa"]]
        em_series = [100 * (g["box"]["pts"] - g["box"]["opp_pts"]) / g["box"]["poss"] for g in gs]
        half = len(em_series) // 2
        per_game = lambda k: (t[k] / t["n_" + k]) if t.get("n_" + k) else None
        lg_tp_d = 34.0  # rough D1 3P% allowed; deviation = defense's 3P "luck"
        tp_d = pct(t["opp_tpm"], t["opp_tpa"])
        n = len(gs)
        ratio = lambda a, b: (t[a] / t[b]) if t.get(b) and t.get("n_" + a) else None
        leads = [(g["box"]["lead"], g["margin"]) for g in gs if g["box"].get("lead") is not None]
        recent = gs[-3:]
        rec_tpa = sum(g["box"]["tpa"] for g in recent)
        tp_hot = (100 * sum(g["box"]["tpm"] for g in recent) / rec_tpa - pct(t["tpm"], t["tpa"])
                  if rec_tpa and t["tpa"] else None)
        venue_run = lambda v: next((i for i, g in enumerate(reversed(gs)) if g["venue"] != v), n)
        home_m = [g["margin"] for g in gs if g["venue"] == 1]
        away_m = [g["margin"] for g in gs if g["venue"] == -1]
        paces = [g["box"]["poss"] for g in gs]
        ft_d = pct(t["opp_ftm"], t["opp_fta"])
        opp_2pa = t["opp_fga"] - t["opp_tpa"]
        chaos = [sum(g["box"].get(k) or 0 for k in ("stl", "blk", "pf", "tech")) for g in gs]
        last_spread = last.get("spread")
        return {
            "g": len(gs), "rest": (today - last["date"]).days,
            "g7": sum((today - g["date"]).days <= 7 for g in gs),
            "streak": streak, "ats_streak": ats_streak,
            "ats_rate": sum(c > 0 for c in covers) / len(covers) if covers else None,
            "ou_rate": sum(o > 0 for o in overs) / len(overs) if overs else None,
            "cover_avg": st.mean(covers) if covers else None,
            "over_avg": st.mean(overs) if overs else None,
            "last_margin": last["margin"], "last_ot": int(last["ot"]), "last_blowout": int(abs(last["margin"]) >= 20),
            "form": st.mean(margins[-3:]) - avg_m, "margin": avg_m, "margin_sd": st.pstdev(margins),
            "oe": pct(t["pts"], poss), "de": pct(t["opp_pts"], poss),
            "em": pct(t["pts"] - t["opp_pts"], poss), "pace": poss / len(gs),
            "efg_o": pct(t["fgm"] + 0.5 * t["tpm"], t["fga"]), "efg_d": pct(t["opp_fgm"] + 0.5 * t["opp_tpm"], t["opp_fga"]),
            "to_o": pct(t["to"], poss), "to_d": pct(t["opp_to"], poss),
            "orb_o": pct(t["orb"], t["orb"] + t["opp_drb"]), "orb_d": pct(t["opp_orb"], t["opp_orb"] + t["drb"]),
            "ftr_o": pct(t["fta"], t["fga"]), "ftr_d": pct(t["opp_fta"], t["opp_fga"]),
            "tpr_o": pct(t["tpa"], t["fga"]), "tpr_d": pct(t["opp_tpa"], t["opp_fga"]),
            "tp_o": pct(t["tpm"], t["tpa"]), "tp_d": tp_d,
            "ft_o": pct(t["ftm"], t["fta"]), "ft_d": pct(t["opp_ftm"], t["opp_fta"]),
            "ast_o": pct(t["ast"], t["fgm"]), "ast_d": pct(t["opp_ast"], t["opp_fgm"]),
            "tp_sd": st.pstdev(tp_pcts) if len(tp_pcts) > 1 else None,
            "close_wins": (sum(g["margin"] > 0 for g in close) / len(close) - 0.5) if close else None,
            "pyth_luck": wins / len(gs) - pyth,
            "stl": per_game("stl"), "blk": per_game("blk"), "pf": per_game("pf"), "tech": per_game("tech"),
            "fbp": per_game("fbp"), "paint": per_game("paint"), "pts_off_to": per_game("pts_off_to"),
            "lead": per_game("lead"), "ot_games": sum(g["ot"] for g in gs),
            "home_share": sum(g["venue"] == 1 for g in gs) / len(gs),
            "trend_em": (st.mean(em_series[half:]) - st.mean(em_series[:half])) if half else None,
            "def_3p_luck": (lg_tp_d - tp_d) if tp_d is not None else None,
            "stl_rate": pct(t["stl"], poss) if t.get("n_stl") else None,
            "blk_rate": pct(t["blk"], opp_2pa) if t.get("n_blk") and opp_2pa else None,
            "pf_rate": pct(t["pf"], poss) if t.get("n_pf") else None,
            "fouls_drawn": per_game("opp_pf"), "drawn_per_stl": ratio("opp_pf", "stl"),
            "opp_tech": per_game("opp_tech"),
            "paint_share": ratio("paint", "pts"), "paint_share_d": ratio("opp_paint", "opp_pts"),
            "fbp_share": ratio("fbp", "pts"), "pto_share": ratio("pts_off_to", "pts"),
            # largest lead minus final margin: teams that build leads and give them back
            "collapse": st.mean(l - m for l, m in leads) if leads else None,
            "blown_leads": sum(l >= 10 and m < 0 for l, m in leads) / n,
            # opponents' free throws are mostly luck from the defense's view (league ~70%)
            "ft_luck_d": (70.0 - ft_d) if ft_d is not None else None,
            "luck_pts_d": (((70.0 - ft_d) / 100 * t["opp_fta"] + (lg_tp_d - tp_d) / 100 * 3 * t["opp_tpa"]) / n
                           if ft_d is not None and tp_d is not None else None),
            "tp_hot": tp_hot, "chaos": st.mean(chaos),
            "last_cover": last.get("cover"), "cover3": sum(c for c in covers[-3:]) if covers else None,
            "cover_sd": st.pstdev(covers) if len(covers) > 1 else None,
            "last_upset": int(last_spread is not None and last_spread >= 5 and last["margin"] > 0),
            "road_trip": venue_run(-1), "home_stand": venue_run(1),
            "blowout_share": sum(abs(m) >= 20 for m in margins) / n,
            "venue_split": (st.mean(home_m) - st.mean(away_m)) if home_m and away_m else None,
            "pace_sd": st.pstdev(paces),
            "form5_em": st.mean(em_series[-5:]) - st.mean(em_series),
            "g14": sum((today - g["date"]).days <= 14 for g in gs),
            "ppg": t["pts"] / n, "oppg": t["opp_pts"] / n,
            "lead_ratio": (st.mean(l for l, _ in leads) / (abs(avg_m) + 1)) if leads else None,
            "tech_games": sum((g["box"].get("tech") or 0) > 0 for g in gs) / n,
            "ot_rate": sum(g["ot"] for g in gs) / n,
        }


def _side_box(r: dict, s: str, o: str) -> dict:
    keys = ("pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb", "to", "ast")
    b = {k: r[f"{s}_{k}"] for k in keys}
    b.update({f"opp_{k}": r[f"{o}_{k}"] for k in keys})
    b["poss"] = (_poss(r, s) + _poss(r, o)) / 2
    for k in gamelog.EXTRA:
        b[k] = r.get(f"{s}_{k}")
        b[f"opp_{k}"] = r.get(f"{o}_{k}")
    return b


def _prob(price):
    """American price -> implied probability (with vig)."""
    if price is None:
        return None
    return -price / (-price + 100) if price < 0 else 100 / (price + 100)


def _skew(a, b):
    pa, pb = _prob(a), _prob(b)
    return None if pa is None or pb is None else pa - pb


def _bucket(x, edges):
    """Range label like '[-7,-3.5)' so a level reads as the spread band it is."""
    if x is None:
        return None
    lo = "-inf"
    for e in edges:
        if x < e:
            return f"[{lo},{e:g})"
        lo = f"{e:g}"
    return f"[{lo},inf)"


def _game_extras(f: dict, r: dict, hs: dict, as_: dict, meet: dict | None) -> None:
    """Game-level oddities: market shape, matchups, rematches, placebos."""
    g = lambda k: f.get(k)
    mul = lambda a, b: a * b if a is not None and b is not None else None
    cs, ct = r["close_spread"], r["close_total"]
    f["skew_spread"] = _skew(r["close_home_price"], r["close_away_price"])
    f["skew_total"] = _skew(r["close_over_price"], r["close_under_price"])
    f["open_skew_spread"] = _skew(r["open_home_price"], r["open_away_price"])
    f["open_skew_total"] = _skew(r["open_over_price"], r["open_under_price"])
    f["spread_half"] = int(abs(cs) % 1 == 0.5)
    f["total_half"] = int(ct % 1 == 0.5) if ct is not None else None
    pace = (hs["pace"] + as_["pace"]) / 2
    f["total_per_poss"] = 100 * ct / pace if ct is not None else None
    if ct is not None:
        f["h_imp_vs_ppg"] = (ct - cs) / 2 - (hs["ppg"] + as_["oppg"]) / 2
        f["a_imp_vs_ppg"] = (ct + cs) / 2 - (as_["ppg"] + hs["oppg"]) / 2
        f["total_vs_avgs"] = ct - (hs["ppg"] + hs["oppg"] + as_["ppg"] + as_["oppg"]) / 2
    f["spread_vs_margins"] = -cs - (hs["margin"] - as_["margin"]) / 2
    f["abs_move_spread"] = abs(g("spread_move")) if g("spread_move") is not None else None
    f["abs_move_total"] = abs(g("total_move")) if g("total_move") is not None else None
    f["x_paint_blk_h"] = mul(hs.get("paint_share"), as_.get("blk_rate"))
    f["x_paint_blk_a"] = mul(as_.get("paint_share"), hs.get("blk_rate"))
    f["x_paint_blk"] = (f["x_paint_blk_h"] - f["x_paint_blk_a"]
                        if f["x_paint_blk_h"] is not None and f["x_paint_blk_a"] is not None else None)
    f["x_tpr"] = hs["tpr_o"] * as_["tpr_d"] / 100 + as_["tpr_o"] * hs["tpr_d"] / 100
    f["x_ftr"] = hs["ftr_o"] * as_["ftr_d"] / 100 + as_["ftr_o"] * hs["ftr_d"] / 100
    f["x_orb"] = hs["orb_o"] * as_["orb_d"] / 100 - as_["orb_o"] * hs["orb_d"] / 100
    f["x_to"] = as_["to_o"] * hs["to_d"] / 100 - hs["to_o"] * as_["to_d"] / 100
    f["x_pace_density"] = (hs["pace"] + as_["pace"]) * (hs["g7"] + as_["g7"])
    f["abs_d_pace"] = abs(hs["pace"] - as_["pace"])
    f["x_chaos"] = hs["chaos"] * as_["chaos"]
    f["x_luck"] = mul(hs.get("luck_pts_d"), as_.get("luck_pts_d"))
    f["rematch"] = int(meet is not None)
    f["prev_margin"] = meet["margin"] if meet else None
    f["prev_cover"] = meet["cover"] if meet else None
    f["pl_name_len"] = len(r["home"]) - len(r["away"])
    f["pl_id_mod7"] = int(r["game_id"]) % 7
    f["pl_alpha"] = int(r["home"] < r["away"])
    f["pl_hash"] = (int(r["game_id"]) * 2654435761 % 2 ** 32) / 2 ** 32
    conf = lambda c: C.D1_CONFERENCES.get(c, c or "?")
    hc, ac = conf(r["home_conf"]), conf(r["away_conf"])
    d = date.fromisoformat(r["date"])
    f["c_home_conf"], f["c_away_conf"] = hc, ac
    f["c_weekday"] = "MTWRFSU"[d.weekday()]
    f["c_month"] = str(d.month)
    f["c_month_conf"] = f"{d.month}:{hc}"
    f["c_weekday_month"] = f"{'MTWRFSU'[d.weekday()]}:{d.month}"
    f["c_conf_pair"] = hc if hc == ac else "non-conf"
    f["c_spread_bucket"] = _bucket(cs, [-20, -12, -7, -3.5, 0, 3.5, 7, 12])
    f["c_total_bucket"] = _bucket(ct, [125, 135, 142, 150, 158])


def season_rows(season: int) -> list[dict]:
    rows = sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"]))
    if not rows:
        return []
    teams: dict[str, Team] = defaultdict(Team)
    meetings: dict[tuple, dict] = {}  # (home, away) -> last meeting, from this home team's view
    first = date.fromisoformat(rows[0]["date"])
    out = []
    for r in rows:
        d = date.fromisoformat(r["date"])
        margin, total = r["h_pts"] - r["a_pts"], r["h_pts"] + r["a_pts"]
        # Lines the game log flags (lab/lines.py): a flagged close keeps its number as a feature but
        # gives no cover result, for the target or for either team's ATS history; flagged opens are
        # blanked with their prices. Totals' closes are never flagged.
        spread_ok = lines.close_ok(r)
        r = {**lines.clean(r), **{k: r[k] for k in ("close_spread", "close_home_price", "close_away_price")}}
        cs, ct = r["close_spread"], r["close_total"]
        cover = margin + cs if cs is not None and spread_ok else None
        over = total - ct if ct is not None else None
        hs, as_ = teams[r["home"]].stats(d), teams[r["away"]].stats(d)
        if cs is not None and hs and as_:
            f = {"season": season, "date": r["date"], "game_id": r["game_id"], "home": r["home"], "away": r["away"],
                 "spread": cs, "total": ct, "abs_spread": abs(cs), "home_fav": int(cs < 0),
                 "open_spread": r["open_spread"], "open_total": r["open_total"],
                 "spread_move": (cs - r["open_spread"]) if r["open_spread"] is not None else None,
                 "total_move": (ct - r["open_total"]) if ct is not None and r["open_total"] is not None else None,
                 "neutral": int(r["neutral"]), "conf_game": int(r["conf_game"]), "month": d.month,
                 "weekday": d.weekday(), "season_day": (d - first).days,
                 "cover": cover, "over": over,
                 "cover_open": margin + r["open_spread"] if r["open_spread"] is not None and spread_ok else None,
                 "over_open": total - r["open_total"] if r["open_total"] is not None else None,
                 # prices for honest ROI (None -> grade at -110)
                 "px_home": r["close_home_price"], "px_away": r["close_away_price"],
                 "px_over": r["close_over_price"], "px_under": r["close_under_price"],
                 "px_home_open": r["open_home_price"], "px_away_open": r["open_away_price"],
                 "px_over_open": r["open_over_price"], "px_under_open": r["open_under_price"]}
            for k in TEAM_STATS:
                hv, av = hs.get(k), as_.get(k)
                f[f"h_{k}"], f[f"a_{k}"] = hv, av
                f[f"d_{k}"] = hv - av if hv is not None and av is not None else None
            for k in SUM_STATS:
                hv, av = hs.get(k), as_.get(k)
                f[f"s_{k}"] = hv + av if hv is not None and av is not None else None
            _game_extras(f, r, hs, as_, meetings.get((r["home"], r["away"])))
            out.append(f)
        venue = 0 if r["neutral"] else 1
        for s, o, team, v, m, cv in (("h", "a", r["home"], venue, margin, cover),
                                     ("a", "h", r["away"], -venue, -margin, -cover if cover is not None else None)):
            sp = (cs if s == "h" else -cs) if cs is not None else None
            teams[team].add({"date": d, "margin": m, "venue": v, "ot": r["periods"] > 2, "spread": sp,
                             "cover": cv, "over": over, "box": _side_box(r, s, o)})
        meet = lambda m, cv: {"margin": m, "cover": cv}
        meetings[(r["home"], r["away"])] = meet(margin, cover)
        meetings[(r["away"], r["home"])] = meet(-margin, -cover if cover is not None else None)
    return out


def table(seasons=range(2015, 2028), refresh: bool = False) -> list[dict]:
    """All seasons' feature rows, cached; rebuilt when a game log is newer than the cache."""
    seasons = list(seasons)
    OUT.mkdir(exist_ok=True)
    cache = OUT / "features.pkl"
    logs = [gamelog.path(s) for s in seasons if gamelog.path(s).exists()]
    if (not refresh and cache.exists() and logs
            and cache.stat().st_mtime > max(p.stat().st_mtime for p in logs)):
        rows = pickle.loads(cache.read_bytes())
        if {r["season"] for r in rows} >= {int(p.stem) for p in logs}:
            return [r for r in rows if r["season"] in seasons]
    rows = [r for s in seasons for r in season_rows(s)]
    cache.write_bytes(pickle.dumps(rows))
    return rows
