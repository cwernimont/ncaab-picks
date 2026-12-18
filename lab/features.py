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
]
GAME_STATS = ["spread", "total", "abs_spread", "home_fav", "spread_move", "total_move",
              "neutral", "conf_game", "month", "weekday", "season_day", "open_spread", "open_total"]
FEATURES = (GAME_STATS + [f"h_{s}" for s in TEAM_STATS] + [f"a_{s}" for s in TEAM_STATS]
            + [f"d_{s}" for s in TEAM_STATS])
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
        }


def _side_box(r: dict, s: str, o: str) -> dict:
    keys = ("pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb", "to", "ast")
    b = {k: r[f"{s}_{k}"] for k in keys}
    b.update({f"opp_{k}": r[f"{o}_{k}"] for k in keys})
    b["poss"] = (_poss(r, s) + _poss(r, o)) / 2
    for k in gamelog.EXTRA:
        b[k] = r.get(f"{s}_{k}")
    return b


def season_rows(season: int) -> list[dict]:
    rows = sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"]))
    if not rows:
        return []
    teams: dict[str, Team] = defaultdict(Team)
    first = date.fromisoformat(rows[0]["date"])
    out = []
    for r in rows:
        d = date.fromisoformat(r["date"])
        margin, total = r["h_pts"] - r["a_pts"], r["h_pts"] + r["a_pts"]
        cs, ct = r["close_spread"], r["close_total"]
        cover = margin + cs if cs is not None else None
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
                 "cover_open": margin + r["open_spread"] if r["open_spread"] is not None else None,
                 "over_open": total - r["open_total"] if r["open_total"] is not None else None}
            for k in TEAM_STATS:
                hv, av = hs.get(k), as_.get(k)
                f[f"h_{k}"], f[f"a_{k}"] = hv, av
                f[f"d_{k}"] = hv - av if hv is not None and av is not None else None
            out.append(f)
        venue = 0 if r["neutral"] else 1
        for s, o, team, v, m, cv in (("h", "a", r["home"], venue, margin, cover),
                                     ("a", "h", r["away"], -venue, -margin, -cover if cover is not None else None)):
            teams[team].add({"date": d, "margin": m, "venue": v, "ot": r["periods"] > 2,
                             "cover": cv, "over": over, "box": _side_box(r, s, o)})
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
