"""The shadow book: paper trades for every lead R&D has found, run live while real picks are paused.

Each rule is data: an id, a market, an entry point and a predicate over one game (the
line at entry, the book's open, our calibrated model, and both teams' context built
only from games before game day). Every run posts a 1-unit paper pick at the actual
DraftKings price when a rule fires and its entry line exists, locks it, then grades it
like a real pick and records the closing line and CLV. It runs even with PICKS_PAUSED.

Entry points:
  open     the first line we observed (snapshot `lines.first`), bet in the pass that sees it: usually
           the evening before, from `quant lines`, with the ratings we had then. Nothing posts once
           that quote is OPEN_POST_MINUTES old or has moved (`standing`). A rule with `open_only`
           posts only when it still is the book's opener (`lines.open`). Replay: DraftKings' open
           with evening-before information (lab/studies/honest_opener.py).
  first    the line on the board at the day's first full run (10:07 ET), what you get by looking in
           the morning; in the replay, a point half-way from the open to the close
  pregame  the line on the board within PREGAME_MINUTES of tip; in the replay, the close
  close    the last line we can see before tip (in practice the same run as pregame); replay: the close

Every pick also records how far the line had moved against its side since the book's
open (`move`) and whether the #5 guard would have vetoed it (`vetoed`); vetoed picks are
still posted, so the guard can be measured rule by rule instead of assumed.

The ledger (`data/shadow.csv`, store branch) is append-only like picks.csv: once posted,
only result, scores, profit and the close change. `report()` is the dashboard's view
(docs/CONTRACTS.md, `site/data/shadow.json`). Standard library only.
"""
import csv
import json
import math
import statistics as st
from collections import defaultdict
from dataclasses import asdict, dataclass, fields
from datetime import date, datetime, timedelta
from typing import Callable
from zoneinfo import ZoneInfo

from quant import config as C
from quant.betting import ledger, markets
from quant.data import espn, gamelog
from quant.data import snapshots as slate

# --- team context: what each team had done before game day -----------------------

def _poss(r: dict, s: str) -> float:
    return r[f"{s}_fga"] - r[f"{s}_orb"] + r[f"{s}_to"] + 0.475 * r[f"{s}_fta"]


class Teams:
    """Running season-to-date state per team, fed from the game log in date order.

    The numbers match lab/features.py (same definitions), so rules found there mean the
    same thing here. A team needs 3 games before it has any context."""

    BOX = ("pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "ast")

    def __init__(self):
        self.games: dict[str, list[dict]] = defaultdict(list)
        self.scheduled: dict[str, str] = {}  # live: each team's last scheduled date, tonight's games included
        self.tot: dict[str, dict] = defaultdict(lambda: defaultdict(float))
        self.conf: dict[str, str] = {}

    def add(self, r: dict) -> None:
        margin, total = r["h_pts"] - r["a_pts"], r["h_pts"] + r["a_pts"]
        cs, ct = r["close_spread"], r["close_total"]
        # pre-2026 neutral-site spreads are often for the wrong team (lab/studies/spots.py: spread_ok)
        cover = margin + cs if cs is not None and not (r["neutral"] and int(r["date"][:4]) < 2026) else None
        over = total - ct if ct is not None else None
        poss = (_poss(r, "h") + _poss(r, "a")) / 2
        venue = 0 if r["neutral"] else 1
        for s, o, v, m, cv in (("h", "a", venue, margin, cover), ("a", "h", -venue, -margin,
                                                                  -cover if cover is not None else None)):
            team = r["home" if s == "h" else "away"]
            pts, opp = r[f"{s}_pts"], r[f"{o}_pts"]
            self.conf[team] = C.D1_CONFERENCES.get(r[f"{'home' if s == 'h' else 'away'}_conf"], "")
            chaos = sum(r.get(f"{s}_{k}") or 0 for k in ("stl", "blk", "pf", "tech"))
            self.games[team].append({"date": r["date"], "venue": v, "cover": cv, "over": over, "poss": poss,
                                     "em": 100 * (pts - opp) / poss if poss else 0.0, "chaos": chaos})
            t = self.tot[team]
            for k in self.BOX:
                t[k] += r[f"{s}_{k}"]
            t["opp_fta"] += r[f"{o}_fta"]
            t["opp_fga"] += r[f"{o}_fga"]
            ot = r.get(f"{o}_tech")
            if ot is not None:
                t["opp_tech"] += ot
                t["n_opp_tech"] += 1

    def context(self, team: str) -> dict:
        gs = self.games.get(team) or []
        if len(gs) < 3:
            return {}
        t, n = self.tot[team], len(gs)
        pct = lambda a, b: 100 * t[a] / t[b] if t[b] else None
        covers = [g["cover"] for g in gs if g["cover"] is not None]
        overs = [g["over"] for g in gs if g["over"] is not None]
        ats = 0
        for c in reversed(covers):
            w = 1 if c > 0 else -1 if c < 0 else 0
            if w == 0 or (ats and (ats > 0) != (w > 0)):
                break
            ats += w
        ems = [g["em"] for g in gs]
        stand = next((i for i, g in enumerate(reversed(gs)) if g["venue"] != 1), n)
        # last game's possessions vs the mean of the team's earlier games (needs 4+ games)
        pace_dev = gs[-1]["poss"] - st.mean(g["poss"] for g in gs[:-1]) if n >= 4 else None
        return {
            "g": n, "ats_streak": ats,
            "ats_rate": sum(c > 0 for c in covers) / len(covers) if covers else None,
            "cover_avg": st.mean(covers) if covers else None,
            "over_avg": st.mean(overs) if overs else None,
            "ou_rate": sum(o > 0 for o in overs) / len(overs) if overs else None,
            "home_stand": stand, "form5_em": st.mean(ems[-5:]) - st.mean(ems),
            "tpr_o": pct("tpa", "fga"), "tp_o": pct("tpm", "tpa"), "ft_o": pct("ftm", "fta"),
            "ast_o": pct("ast", "fgm"), "ftr_d": pct("opp_fta", "opp_fga"), "ppg": t["pts"] / n,
            "opp_tech": t["opp_tech"] / t["n_opp_tech"] if t["n_opp_tech"] else None,
            "chaos": st.mean(g["chaos"] for g in gs),
            "last_pace_dev": pace_dev, "last_date": max(gs[-1]["date"], self.scheduled.get(team, "")),
        }


def season_teams(season: int, before: str) -> Teams:
    """Context for a live day: every logged game of the season before `before` (YYYY-MM-DD)."""
    T = Teams()
    for r in sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"])):
        if r["date"] < before:
            T.add(r)
    T.scheduled = slate.scheduled(date.fromisoformat(before))
    return T


# --- the game a rule sees ---------------------------------------------------------

def view(*, day: str, game_id: str, home: str, away: str, neutral: bool, entry: dict, opened: dict,
         m: float | None, t: float | None, h: dict, a: dict, h_conf: str, a_conf: str,
         rubric: dict | None = None, minor_post: bool = False,
         m_eff: float | None = None, t_eff: float | None = None, mkt: float | None = None,
         recent: float | None = None) -> dict:
    """One game as every rule sees it, live or in the replay.

    entry / opened: {home_spread, home_price, away_price, total, over_price, under_price}
    (opened = the book's opening line, for moves). m, t: calibrated model margin and total.
    rubric: {"home"|"away": {"score", "rank", "games"}} from that morning's team profiles.
    minor_post: an NIT/CBI/CIT-type game (the Model's `proj.minor_post`); no rule bets those.
    m_eff, t_eff: the plain efficiency model's margin and total, calibrated to the same slate.
    mkt, recent: the market number and the teams' recent opener moves for the rule's own market, toward home / the
    over (quant/model/memory.py); only for rules with `market_memory`."""
    return {"date": day, "month": int(day[5:7]), "game_id": game_id, "home": home, "away": away,
            "neutral": bool(neutral), "line": entry, "open": opened, "m": m, "t": t, "h": h, "a": a,
            "h_conf": h_conf, "a_conf": a_conf, "rubric": rubric or {}, "minor_post": bool(minor_post),
            "m_eff": m_eff, "t_eff": t_eff, "mkt": mkt, "recent": recent}


def side_line(line: dict, market: str, side: str) -> float | None:
    if market == "total":
        return line.get("total")
    hs = line.get("home_spread")
    return None if hs is None else hs if side == "home" else -hs


def side_price(line: dict, side: str) -> int | None:
    return line.get(f"{side}_price")


def dog(g: dict) -> str | None:
    hs = g["line"].get("home_spread")
    return None if not hs else "home" if hs > 0 else "away"


def model_side(g: dict, market: str) -> tuple[str | None, float]:
    """The model's side at the entry line and its gap in points."""
    if market == "spread":
        hs = g["line"].get("home_spread")
        if hs is None or g["m"] is None:
            return None, 0.0
        e = g["m"] + hs
        return ("home" if e > 0 else "away"), abs(e)
    tot = g["line"].get("total")
    if tot is None or g["t"] is None:
        return None, 0.0
    e = g["t"] - tot
    return ("over" if e > 0 else "under"), abs(e)


def move_against(g: dict, market: str, side: str) -> float | None:
    """Points the market moved away from `side` between the book's open and our entry
    (positive = against us: more points for us now because the money went the other way)."""
    now, then = side_line(g["line"], market, side), side_line(g["open"], market, side)
    if now is None or then is None:
        return None
    if market == "total" and side == "over":
        return then - now
    return now - then


def vetoed(move: float | None, market: str) -> bool:
    """The #5 guard: did the line move hard against us since the open?"""
    return move is not None and move >= C.SHADOW_VETO_MOVE[market]


# --- the rules --------------------------------------------------------------------

def _ctx(g, side, k):
    return (g["h"] if side == "h" else g["a"]).get(k)


def _z(x, mu_sd):
    return None if x is None else (x - mu_sd[0]) / mu_sd[1]


def _zprod(a, b):
    return None if a is None or b is None else a * b


def _d(g, k):
    h, a = g["h"].get(k), g["a"].get(k)
    return None if h is None or a is None else h - a


def _s(g, k):
    h, a = g["h"].get(k), g["a"].get(k)
    return None if h is None or a is None else h + a


# Means and SDs of the 2026 (explore) rows, as lab/scan.py standardized them when it found the
# product and blend rules below (np.std over explore games with that target). Frozen: refitting
# them on newer data would change the rules.
Z_OPEN_SPREAD = {"a_over_avg": (0.45697, 6.80748), "d_home_stand": (-0.31406, 1.41173),
                 "d_ats_rate": (0.00650, 0.25242), "d_tp_o": (0.22300, 4.25469),
                 "d_cover_avg": (0.14296, 6.00195), "a_ats_rate": (0.49943, 0.19082),
                 "a_cover_avg": (0.01604, 4.46144), "a_ftr_d": (35.95966, 6.35266),
                 "a_ou_rate": (0.49247, 0.19422), "h_chaos": (28.29871, 2.86244)}
Z_OPEN_TOTAL = {"s_ppg": (150.57869, 11.66809), "d_tpr_o": (0.13749, 8.10807),
                "s_ft_o": (143.93424, 5.91902), "d_opp_tech": (-0.00419, 0.17525)}
WILD_OPEN = {"d_ats_rate": 2, "d_tp_o": -1, "d_cover_avg": -1, "a_ats_rate": 3, "a_cover_avg": 0.5,
             "a_over_avg": 2, "a_ftr_d": 2, "a_ou_rate": 1, "h_chaos": -2}
WILD_OPEN_CUT = -3.657  # 20th percentile of the blend on 2026 explore games


def _feature(g, name):
    kind, k = name[0], name[2:]
    if kind == "d":
        return _d(g, k)
    if kind == "s":
        return _s(g, k)
    return (g["h"] if kind == "h" else g["a"]).get(k)


def _wild_open(g) -> float | None:
    if not g["h"] or not g["a"]:
        return None
    # lab/scan.py zero-fills a missing feature (it sits at the explore mean)
    return sum(w * (_z(_feature(g, f), Z_OPEN_SPREAD[f]) or 0.0) for f, w in WILD_OPEN.items())


def _neutral_dog(g):
    if not g["neutral"] or g["month"] not in (11, 12):
        return None
    side = dog(g)
    if side is None:
        return None
    mv = move_against(g, "spread", side)  # negative = moved toward the dog already
    if mv is not None and mv <= -1.5:
        return None
    return side


def _ats_skid_dog(g):
    side = dog(g)
    if side is None:
        return None
    s = _ctx(g, side[0], "ats_streak")
    return side if s is not None and s <= -4 else None


def _lopsided(g):
    ph, pa = g["line"].get("home_price"), g["line"].get("away_price")
    if ph is None or pa is None or g["line"].get("home_spread") is None:
        return None
    if ph <= -120 and pa >= -105:
        return "home"
    if pa <= -120 and ph >= -105:
        return "away"
    return None


def _model(market, gap, side=None, price_at_most=None):
    def pick(g):
        s, e = model_side(g, market)
        if s is None or e < gap or (side and s != side):
            return None
        if price_at_most is not None:
            p = side_price(g["line"], s)
            if p is None or p > price_at_most:
                return None
        return s
    return pick


def _when(cond, side):
    def pick(g):
        try:
            return side if cond(g) else None
        except TypeError:  # a missing number (None) never fires
            return None
    return pick


def _total_known(g):
    return g["line"].get("total") is not None


def _edge(market, gap):
    """The model's side at the entry line when the gap is `gap`+ and inside the desk's guardrails
    (MAX_RAW_EDGE; spreads also |spread| <= MAX_ABS_SPREAD). lab/findings/2026-12-19-model-edge.md"""
    def pick(g):
        s, e = model_side(g, market)
        if s is None or e < gap or e > C.MAX_RAW_EDGE[market]:
            return None
        if market == "spread" and abs(g["line"]["home_spread"]) > C.MAX_ABS_SPREAD:
            return None
        return s
    return pick


def _edge_luck(market, gap, part=1.5):
    """The gap rule where `part`+ points of the gap are the edge model's own (3-point luck, four
    factors, totals terms), not the plain efficiency model's: the part DraftKings' opener misses."""
    base = _edge(market, gap)
    k, ke = ("m", "m_eff") if market == "spread" else ("t", "t_eff")

    def pick(g):
        s = base(g)
        if s is None or g[ke] is None:
            return None
        return s if (1 if s in ("home", "over") else -1) * (g[k] - g[ke]) >= part else None
    return pick


# Predicted open-to-close spread move, toward home: ridge regression on every DraftKings opener through
# MOVE_FIT_THROUGH (6,199 games), frozen on purpose so its forward test can't drift. Refit or change
# the cut = a new rule id. lab/findings/2026-12-22-predicted-move.md
MOVE_FIT_THROUGH, MOVE_CUT = "2026-12-21", .02
MOVE_SPREAD = {"const": 0.00406, "eff": 0.16322, "own": 0.43576, "eff_jan": 0.08387, "own_jan": 0.03661, "lean": 10.72441, "line": 0.00608}


def _predicted_move_spread(g):
    """The side whose number and price are worth MOVE_CUT+ a unit if the spread closes where we predict.
    Inputs: the efficiency model's gap to the opener, what the edge model adds to it, both again from
    January to June, and which side DraftKings charges more for. Never bets a game its fit has seen."""
    x, hs, hp, ap = g["line"], g["line"].get("home_spread"), g["line"].get("home_price"), g["line"].get("away_price")
    if None in (hs, g["m"], g["m_eff"]):
        return None
    if g["date"] <= MOVE_FIT_THROUGH or abs(hs) > C.MAX_ABS_SPREAD or abs(g["m"] + hs) > C.MAX_RAW_EDGE["spread"]:
        return None
    k, eff, own, jan = MOVE_SPREAD, g["m_eff"] + hs, g["m"] - g["m_eff"], g["month"] <= 6
    lean = markets.implied(hp) - markets.implied(ap) if hp and ap else 0.0
    move = k["const"] + eff * (k["eff"] + jan * k["eff_jan"]) + own * (k["own"] + jan * k["own_jan"]) + lean * k["lean"] + hs * k["line"]
    return _worth_side("spread", x, move, MOVE_CUT)


def _worth_side(market, line, move, cut):
    """The side worth more than `cut` a unit at `line`'s number and price if it moves `move` points toward home / the over."""
    side, worth = _best_side(market, line, move)
    return side if worth > cut else None


def _best_side(market, line, move):
    """(better side, what it is worth a unit after the cut) if the line moves `move` points toward home / the over."""
    n = line["home_spread" if market == "spread" else "total"]
    # each side's number now, and at the close we expect (a home spread falls as the line moves toward home)
    sides = {"home": (n, n - move), "away": (-n, -n + move)} if market == "spread" else {"over": (n, n + move), "under": (n, n + move)}
    worth = {s: markets.value_at_close(market, s, now, side_price(line, s) or C.DEFAULT_PRICE, close, C.DEFAULT_PRICE) for s, (now, close) in sides.items()}
    best = max(worth, key=worth.get)
    return best, worth[best]


# The same prediction with what the market's own past says (quant/model/memory.py): `mkt`, how far the opener sits from
# past closing lines; `recent`, how both teams' last few openers were moved. Each fit is frozen for its forward test: points of
# move per unit, and how much more from January to June. A refit is a new rule id. They bet anything worth more than 0.
# lab/findings/2026-12-23-market-memory.md (5,601 openers), 2026-12-23-repeat-moves.md (5,569 spreads, 5,610 totals)
FIT_THROUGH = "2026-12-23"
MARKET_SPREAD = {"const": -0.13744, "lean": 9.58667, "line": -0.01093,
                 "eff": (0.16718, 0.02737), "own": (0.45084, -0.05728), "mkt": (0.10029, 0.02959)}
REPEAT_SPREAD = {"const": -0.13692, "lean": 9.51265, "line": -0.00879,
                 "eff": (0.17442, 0.04015), "own": (0.42442, -0.09703), "mkt": (0.09578, 0.00879), "recent": (0.1375, 0.12615)}
REPEAT_TOTAL = {"const": -3.92483, "lean": 15.02571, "line": 0.02563,
                "eff": (0.18551, 0.0154), "own": (0.27342, -0.02774), "mkt": (0.15711, 0.07765), "recent": (0.30816, 0.02854)}


def _market_move(market, fit):
    """The side worth anything at all after the cut if the line closes where `fit` predicts."""
    key, a, b, model, base, sign = (("home_spread", "home", "away", "m", "m_eff", 1) if market == "spread" else
                                    ("total", "over", "under", "t", "t_eff", -1))

    def best(g):
        n, pa, pb = (g["line"].get(k) for k in (key, f"{a}_price", f"{b}_price"))
        if g["date"] <= FIT_THROUGH or None in (n, g[model], g[base], g["mkt"]) or ("recent" in fit and g["recent"] is None):
            return None
        if abs(g[model] + sign * n) > C.MAX_RAW_EDGE[market] or (market == "spread" and abs(n) > C.MAX_ABS_SPREAD):
            return None
        x = {"eff": g[base] + sign * n, "own": g[model] - g[base], "mkt": g["mkt"] + sign * n, "recent": g["recent"]}
        late = g["month"] <= 6
        move = fit["const"] + n * fit["line"] + ((markets.implied(pa) - markets.implied(pb)) * fit["lean"] if pa and pb else 0.0)
        move += sum(v * (fit[k][0] + late * fit[k][1]) for k, v in x.items() if k in fit)
        return _best_side(market, g["line"], move)

    def pick(g):
        found = best(g)
        return found[0] if found and found[1] > 0 else None
    pick.best = best  # what the bet is worth goes in the ledger (`predicted`)
    return pick


def _pace_spike_over(g):
    """Both teams' last game ran 6+ possessions above their own earlier average: over."""
    if not _total_known(g):
        return None
    return "over" if g["h"]["last_pace_dev"] >= 6 and g["a"]["last_pace_dev"] >= 6 else None


# The conference levels R&D's walk-forward chose for 2027 (trained through 2026), frozen.
# lab/findings/2026-12-19-edge-portfolio.md, family F1.
CONF_TOTALS = {"game": {"over": {"ACC", "BSky", "Horz", "Slnd", "Sum"}, "under": {"Metro", "NEC", "SWAC"}},
               "home": {"over": {"BSky", "BSth", "CAA", "Slnd", "Sum"}, "under": {"Metro", "NEC"}},
               "away": {"over": {"ASun", "BSky", "Pat", "Slnd", "Sum"}, "under": {"Metro", "NEC", "SWAC"}}}


def _conf_totals(g):
    if not _total_known(g):
        return None
    vote = 0
    for level, conf in (("game", g["h_conf"] if g["h_conf"] and g["h_conf"] == g["a_conf"] else None),
                        ("home", g["h_conf"]), ("away", g["a_conf"])):
        vote += (conf in CONF_TOTALS[level]["over"]) - (conf in CONF_TOTALS[level]["under"])
    return "over" if vote > 0 else "under" if vote < 0 else None


def _days_since(g, side):
    last = (g["h"] if side == "h" else g["a"]).get("last_date")
    return None if not last else (date.fromisoformat(g["date"]) - date.fromisoformat(last)).days


def _tired_conf_tourney_under(g):
    """March, same-conference game, both teams played yesterday: the conference tournament
    (the live feed carries no tournament tag; R&D tagged games from ESPN's notes): under."""
    if not _total_known(g) or g["month"] != 3 or not g["h_conf"] or g["h_conf"] != g["a_conf"]:
        return None
    return "under" if _days_since(g, "h") == 1 and _days_since(g, "a") == 1 else None


# The frozen no-eFG rubric (lab/findings/2026-12-19-rubric-walkforward.md): offense 40 / defense 60,
# inside each turnovers 40, offensive rebounding 30, FT rate 30. Percentiles as web/js/stats.js.
RUBRIC = [{"weight": 50, "factors": {"to_o": 40, "orb_o": 30, "ftr_o": 30}},
          {"weight": 75, "factors": {"to_d": 40, "orb_d": 30, "ftr_d": 30}}]
RUBRIC_LOW = {"to_o", "efg_d", "orb_d", "ftr_d", "tp_d", "twp_d"}  # lower is better
RUBRIC_MIN_GAMES = 5


def _weighted(pairs):
    tot = cnt = 0
    for w, v in pairs:
        if w and v is not None:
            tot += w * v
            cnt += w
    return tot / cnt if cnt else None


def rubric_scores(profiles: dict[str, dict], cats=RUBRIC) -> dict[str, float | None]:
    """Each team's rubric score from that morning's profiles (ratings.json shape), as
    lab/studies/rubric.py:scores and the Rubric tab compute it (ties share a percentile)."""
    pct = defaultdict(dict)
    for key in {k for c in cats for k, w in c["factors"].items() if w and c["weight"]}:
        vals = sorted((t[key], name) for name, t in profiles.items() if t.get(key) is not None)
        n, lo, i = len(vals), 0, 0
        while i < n:
            j = i
            while j < n and vals[j][0] == vals[i][0]:
                j += 1
            hi = lo + (j - i)
            q = .5 if n == 1 else (lo + hi - 1) / (2 * (n - 1))
            for _, team in vals[i:j]:
                pct[team][key] = 1 - q if key in RUBRIC_LOW else q
            lo, i = hi, j
    return {t: _weighted((c["weight"], _weighted((w, pct[t].get(k)) for k, w in c["factors"].items()))
                         for c in cats) for t in profiles}


def rubric_view(profiles: dict[str, dict], scores: dict, home: str, away: str) -> dict:
    out = {}
    for side, team in (("home", home), ("away", away)):
        p = profiles.get(team) or {}
        out[side] = {"score": scores.get(team), "rank": p.get("rank"), "games": p.get("games")}
    return out


def _rubric_disagree(g):
    """Back the team the frozen rubric ranks higher when our power rank says the other one."""
    r = g["rubric"]
    h, a = r.get("home") or {}, r.get("away") or {}
    if g["line"].get("home_spread") is None or min(h.get("games") or 0, a.get("games") or 0) < RUBRIC_MIN_GAMES:
        return None
    gap = h["score"] - a["score"]
    if gap * (h["rank"] - a["rank"]) <= 0:  # rank: lower is better, so agreement gives <= 0
        return None
    return "home" if gap > 0 else "away"


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    market: str        # spread | total
    entry: str         # open | pregame | close
    pick: Callable     # view -> side | None
    source: str        # findings file
    explore: str       # seasons it was found on: replay seasons after these are its holdout
    # watch | candidate | live. Declared candidate = met the replay bar on a clean holdout
    # (lab/findings/2026-12-19-shadow-book.md); live only by a PR. Forward results can raise
    # watch to candidate in report(), never to live.
    # retired = hundreds of replay bets say it doesn't pay: posts nothing new, its record stays on the board (lab/findings/2026-12-29-confidence.md).
    status: str = "watch"
    # What backs it: "replay" (a replay holdout), "walk-forward" (R&D's walk-forward grade), or
    # "forward-only" (every replay number is its own fit season or the season that picked it, so
    # only forward shadow bets count; lab/findings/2026-12-19-edge-portfolio.md).
    evidence: str = "replay"
    open_only: bool = False  # entry "open" only when our first line is still the book's opener
    # How far an opener bet may slip and still be worth taking in every replay season: (points, cents on
    # the price), one or the other. (0, 0): only the number and price posted. Told in phone alerts.
    slip: tuple[float, int] = (0.0, 0)
    exact: str = ""  # the precise test, when `name` puts it in plain words
    market_memory: bool = False  # reads view["mkt"] and view["recent"], worked out only for rules that ask


SIT = "lab/findings/2026-12-18-situations-and-market.md"
STRAT = "lab/findings/2026-12-18-betting-strategy.md"
SCAN = "lab/findings/2026-12-18-outlier-hunt.md"
EDGE = "lab/findings/2026-12-19-model-edge.md"
PORT = "lab/findings/2026-12-19-edge-portfolio.md"
RUBRIC_WF = "lab/findings/2026-12-19-rubric-walkforward.md"
MOVE = "lab/findings/2026-12-22-honest-opener.md"
MARCH = "lab/findings/2026-12-19-march.md"
PREDICT = "lab/findings/2026-12-22-predicted-move.md"
MEMORY = "lab/findings/2026-12-23-market-memory.md"
REPEAT = "lab/findings/2026-12-23-repeat-moves.md"
# What each rule's line move is worth after the cut: lab/findings/2026-12-22-clv-value.md (VALUE below).

RULES = [
    # issue #25 and its comments
    Rule("neutral-dog-open", "Nov-Dec neutral-site underdog at the DraftKings opener (skip if already 1.5+ toward the dog)",
         "spread", "open", _neutral_dog, SIT, "2026", status="retired"),  # was a candidate until VALUE: its move is worth -2.4%, 50.1% of 1,186 older closes
    Rule("ats-skid-dog", "Underdog on 4+ straight non-covers", "spread", "pregame", _ats_skid_dog, SIT, "2015-2022",
         evidence="forward-only", status="retired"),  # out of sample 51.6% (589), PORT
    Rule("lopsided-open-juice", "Opening price leans hard one way: take the expensive side",
         "spread", "open", _lopsided, SIT, "2026",
         exact="Opening juice -120 or worse vs -105 or better: back the dear side", status="retired"),
    Rule("model-under-open-3", "Model under at the opener, gap 3+", "total", "open", _model("total", 3, "under"), STRAT, "2026",
         "candidate"),
    Rule("shade-agree-spread", "Model and DraftKings' price lean the same way on the spread",
         "spread", "close", _model("spread", 2, price_at_most=-115), STRAT, "2026",
         exact="Model spread side, gap 2+, DraftKings already charging -115 or more for it", status="retired"),
    Rule("shade-agree-total-open", "Model and the opening price lean the same way on the total",
         "total", "open", _model("total", 3, price_at_most=-112), STRAT, "2026", "candidate",
         exact="Model total side at the opener, gap 3+, priced -112 or worse"),
    # walk-forward 649-529 (55.1%), +5.1%, p 0.033, 3/3 blocks, CLV +0.31 (PORT)
    Rule("dk-dog-10-open", "Underdog of 10+ at the DraftKings opener", "spread", "open",
         lambda g: dog(g) if abs(g["line"].get("home_spread") or 0) >= 10 else None, PORT, "2026",
         evidence="walk-forward", status="retired"),  # was a candidate until VALUE: its move is worth -3.3%, 51.9% of 9,105 older closes
    Rule("ats-contrarian", "Fade covering teams: road team covering 38% or less, back it at the opener",
         "spread", "open", _when(lambda g: g["a"]["ats_rate"] <= 0.381, "away"), SCAN, "2026", evidence="forward-only", status="retired"),
    # the rest of the outlier board (quant/research/outliers.json, HOLDS / THIN rows)
    Rule("home-dog-12", "Home underdog of 12+", "spread", "close",
         _when(lambda g: g["line"]["home_spread"] >= 12, "home"), SCAN, "2015-2023"),
    Rule("maac-conf-under", "MAAC conference game: under", "total", "close",
         _when(lambda g: _total_known(g) and g["h_conf"] == g["a_conf"] == "Metro", "under"), SCAN, "2015-2023"),
    Rule("maac-road-under", "MAAC road team: under", "total", "close",
         _when(lambda g: _total_known(g) and g["a_conf"] == "Metro", "under"), SCAN, "2015-2023"),
    Rule("maac-home-under", "MAAC home team: under", "total", "close",
         _when(lambda g: _total_known(g) and g["h_conf"] == "Metro", "under"), SCAN, "2015-2023"),
    Rule("nec-road-under", "NEC road team: under", "total", "close",
         _when(lambda g: _total_known(g) and g["a_conf"] == "NEC", "under"), SCAN, "2015-2023"),
    Rule("nec-home-under", "NEC home team: under", "total", "close",
         _when(lambda g: _total_known(g) and g["h_conf"] == "NEC", "under"), SCAN, "2015-2023", status="retired"),
    Rule("summit-home-over", "Summit League home team: over", "total", "close",
         _when(lambda g: _total_known(g) and g["h_conf"] == "Sum", "over"), SCAN, "2015-2023"),
    Rule("bigsouth-home-over", "Big South home team: over", "total", "close",
         _when(lambda g: _total_known(g) and g["h_conf"] == "BSth", "over"), SCAN, "2015-2023"),
    Rule("ivy-road-away", "Ivy League road team: back it", "spread", "close",
         _when(lambda g: g["line"].get("home_spread") is not None and g["a_conf"] == "Ivy", "away"), SCAN, "2015-2023"),
    Rule("road-form-slump", "Road team playing well below its season form: back it",
         "spread", "open", _when(lambda g: g["a"]["form5_em"] <= -6.43, "away"), SCAN, "2026", evidence="forward-only",
         exact="Road team's last-5 efficiency margin 6.4+ below its season: back it at the opener", status="retired"),
    Rule("road-over-homestand", "Road team's totals and the home team's homestand pull opposite ways: back the road team",
         "spread", "open", _when(lambda g: _zprod(_z(g["a"]["over_avg"], Z_OPEN_SPREAD["a_over_avg"]),
                                                  _z(_d(g, "home_stand"), Z_OPEN_SPREAD["d_home_stand"])) <= -0.345,
                                 "away"), SCAN, "2026", evidence="forward-only",
         exact="Road team's points past the total x homestand gap (z) <= -0.345: back it at the opener", status="retired"),
    Rule("tpr-gap-under", "Road team shoots far more threes than the home team: under", "total", "open",
         _when(lambda g: _total_known(g) and _d(g, "tpr_o") <= -6.73, "under"), SCAN, "2026", evidence="forward-only",
         exact="3-point attempt rate gap (home - road) <= -6.73: under at the opener", status="retired"),
    Rule("ppg-tpr-under", "Scoring and the gap in threes taken both run high, or both low: under", "total", "open",
         _when(lambda g: _total_known(g) and _zprod(_z(_s(g, "ppg"), Z_OPEN_TOTAL["s_ppg"]),
                                                    _z(_d(g, "tpr_o"), Z_OPEN_TOTAL["d_tpr_o"])) >= 0.512,
               "under"), SCAN, "2026", evidence="forward-only",
         exact="Combined ppg x 3PA-rate gap (z) >= 0.512: under at the opener", status="retired"),
    Rule("road-assist-under", "Road team's assist rate 57.5+: under at the opener", "total", "open",
         _when(lambda g: _total_known(g) and g["a"]["ast_o"] >= 57.5, "under"), SCAN, "2026", evidence="forward-only", status="retired"),
    Rule("ft-tech-under", "Free-throw shooting and technicals pull opposite ways: under", "total", "open",
         _when(lambda g: _total_known(g) and _zprod(_z(_s(g, "ft_o"), Z_OPEN_TOTAL["s_ft_o"]),
                                                    _z(_d(g, "opp_tech"), Z_OPEN_TOTAL["d_opp_tech"])) <= -0.459,
               "under"), SCAN, "2026", evidence="forward-only",
         exact="Combined FT% x opponents' technicals gap (z) <= -0.459: under at the opener", status="retired"),
    Rule("wild-blend-open", "Kitchen sink: nine odd stats that favor the road team",
         "spread", "open", _when(lambda g: _wild_open(g) <= WILD_OPEN_CUT, "away"), SCAN, "2026", evidence="forward-only",
         exact="Outrageous-weight blend of 9 ATS/shooting features, bottom 20%: back the road team at the opener", status="retired"),
    # the edge projection at our first line (EDGE section 2; lab/findings/2026-12-19-edge-rules.md).
    # "open" posts only at DraftKings' opener, when it appears; "first" bets the morning (10:07 ET) line.
    # Candidates: coefficients fit walk-forward (never on the graded season) and every pre-set gap
    # (2/3/4 spreads, 3/4/6 totals) wins in both seasons with CLV 95% above 0. The thresholds were
    # picked having seen both seasons, so there is no clean single-season holdout (explore 2026-2027).
    Rule("edge-spread-open", "Edge model's spread side at the opener, gap 3+", "spread", "open", _edge("spread", 3),
         EDGE, "2026-2027", "candidate", evidence="walk-forward", open_only=True),
    Rule("edge-total-open", "Edge model's total side at the opener, gap 4+", "total", "open", _edge("total", 4),
         EDGE, "2026-2027", "candidate", evidence="walk-forward", open_only=True),
    # issue #29, evening information, 2026-27: spreads 62.5% (120), +18.9%; totals 58.2% (488), +11.0%.
    # Every cut of the luck part from 0.5 to 2.5 points wins in both seasons (2026-12-22-honest-opener.md).
    Rule("edge-luck-spread-open", "Edge model's spread side at the opener, when luck and the four factors drive the gap",
         "spread", "open", _edge_luck("spread", 3), MOVE, "2026-2027", "candidate", evidence="walk-forward", open_only=True,
         exact="Edge spread side at the opener, gap 3+, 1.5+ of it from the luck and four-factor terms",
         slip=(0.5, 10)),  # +1.3% half a point worse, +0.4% ten cents dearer; no other candidate can slip (lab/findings/2026-12-23-alert-limits.md)
    Rule("edge-luck-total-open", "Edge model's total side at the opener, when luck and the four factors drive the gap",
         "total", "open", _edge_luck("total", 4), MOVE, "2026-2027", "candidate", evidence="walk-forward", open_only=True,
         exact="Edge total side at the opener, gap 4+, 1.5+ of it from the luck, four-factor and totals terms"),
    # Forward paper test, pre-registered in lab/IDEAS.md: the replay picked this cut, so only new games count.
    Rule("predicted-move-spread-open", "Spread we expect to move enough to beat the cut", "spread", "open",
         _predicted_move_spread, PREDICT, "2026-2027", evidence="forward-only", open_only=True,
         exact="Predicted open-to-close move makes the opener worth 2%+ a unit at its real price (fit frozen 2026-12-21)"),
    Rule("market-move-spread-open", "Spread we expect to move, counting what past closing lines say about both teams", "spread", "open",
         _market_move("spread", MARKET_SPREAD), MEMORY, "2026-2027", evidence="forward-only", open_only=True, market_memory=True,
         exact="Predicted open-to-close move, market number included, makes the opener worth more than 0 a unit at its real price (fit frozen 2026-12-23)"),
    Rule("repeat-move-spread-open", "Spread we expect to move, counting teams whose openers keep getting bet the same way", "spread", "open",
         _market_move("spread", REPEAT_SPREAD), REPEAT, "2026-2027", evidence="forward-only", open_only=True, market_memory=True,
         exact="Predicted move, market number and both teams' last 5 opener moves included, makes the opener worth more than 0 a unit (fit frozen 2026-12-23)"),
    Rule("repeat-move-total-open", "Total we expect to move, counting teams whose openers keep getting bet the same way", "total", "open",
         _market_move("total", REPEAT_TOTAL), REPEAT, "2026-2027", evidence="forward-only", open_only=True, market_memory=True,
         exact="Predicted move, market number and both teams' last 5 opener moves included, makes the opener worth more than 0 a unit (fit frozen 2026-12-23)"),
    Rule("edge-spread-first", "Edge model's spread side at the morning line, gap 3+", "spread", "first",
         _edge("spread", 3), EDGE, "2026-2027", status="retired"),
    Rule("edge-total-first", "Edge model's total side at the morning line, gap 4+", "total", "first",
         _edge("total", 4), EDGE, "2026-2027", status="retired"),
    # R&D 2026-12-19 watch rules
    Rule("pace-spike-over", "Both teams' last game 6+ possessions above their own average pace: over", "total",
         "pregame", _pace_spike_over, PORT, "2018-2027"),
    Rule("conf-totals-dk", "Conferences that run over or under their totals",
         "total", "pregame", _conf_totals, PORT, "2019-2026",
         exact="Conference totals table (R&D's walk-forward set for 2027): net vote over / under"),
    Rule("rubric-no-shoot-disagree", "Turnovers, rebounds and free throws rate a team above its power rank: back it",
         "spread", "close", _rubric_disagree, RUBRIC_WF, "2015-2023",
         exact="No-eFG rubric (O40/D60; TO/ORB/FTR) ranks a team above where our power rank does: back it", status="retired"),
    Rule("conf-tourney-under-both-b2b", "March conference game, both teams played yesterday (conference tournament): under",
         "total", "close", _tired_conf_tourney_under, MARCH, "2015-2023"),
]
BY_ID = {r.id: r for r in RULES}


def fire(rule: Rule, g: dict) -> str | None:
    """The side `rule` bets in game `g`, or None. Needs the entry line for its market.

    Minor postseason games (NIT/CBI/CIT) never fire: every rule was found on, and its replay
    is mostly, regular-season games, and those events run on motivation and opt-outs no rule
    sees (lab/findings/2026-12-19-edge-rules.md, "Minor postseason games: skip")."""
    if g.get("minor_post"):
        return None
    if side_line(g["line"], rule.market, "home" if rule.market == "spread" else "over") is None:
        return None
    try:
        return rule.pick(g)
    except (TypeError, KeyError):  # a missing number or context never fires
        return None


# --- the ledger -------------------------------------------------------------------

@dataclass
class Paper:
    shadow_id: str      # "<game id>-<rule id>", plus "-<date>" when a postponed game is bet again on its new day
    rule: str
    date: str
    posted_at: str
    entry_at: str       # when the entry quote was seen (open: lines.first; else the posting run)
    tipoff: str
    game_id: str
    away: str
    home: str
    neutral: bool
    market: str
    side: str
    entry: str          # open | pregame | close
    line: float         # bettor's side, as markets/picks
    price: int
    book: str
    open_line: float | None  # the book's opening number, bettor's side
    move: float | None       # points moved against us from the open to entry
    vetoed: bool             # the #5 guard would have skipped it
    units: float = 1.0
    result: str = "pending"  # pending / W / L / P / void
    away_score: int | None = None
    home_score: int | None = None
    profit: float | None = None
    close_line: float | None = None
    close_price: int | None = None
    model_edge: float | None = None  # points the calibrated model sat toward `side` when posted; blank before 2026-12-23
    predicted: float | None = None  # return after the cut we expected when posted, for rules that predict the move; blank before 2026-12-29

    @property
    def clv(self) -> float | None:
        if self.close_line is None:
            return None
        if self.market == "spread" or self.side == "under":
            return self.line - self.close_line
        return self.close_line - self.line

    @property
    def worth(self) -> float | None:
        """Expected profit per unit if the close was fair (markets.value_at_close)."""
        if self.close_line is None:
            return None
        return markets.value_at_close(self.market, self.side, self.line, self.price, self.close_line, self.close_price)

    @property
    def matchup(self) -> str:
        return f"{self.away} {'vs' if self.neutral else '@'} {self.home}"

    @property
    def late(self) -> bool:
        """Written long after its quote was seen, so nobody could have counted on that price (every
        opener bet the 10:07 run wrote before 2026-12-23). Kept in the ledger, left out of the
        record that promotes a rule."""
        return bool(self.entry_at) and _ts(self.posted_at) - _ts(self.entry_at) > C.OPEN_POST_MINUTES * 60

    @property
    def confident(self) -> bool:
        """Higher confidence: an opener bet we expected to return more than CONFIDENT_CUT, written while its quote stood."""
        return self.rule in C.CONFIDENT_RULES and self.predicted is not None and self.predicted > C.CONFIDENT_CUT and not self.late

    def settle(self, result: str, home_score=None, away_score=None) -> None:
        self.result = result
        self.home_score, self.away_score = home_score, away_score
        self.profit = {"W": round(self.units * markets.payout(self.price), 4), "L": -self.units}.get(result, 0.0)


FIELDS = [f.name for f in fields(Paper)]
_CAST = {"neutral": lambda s: s == "True", "vetoed": lambda s: s == "True", "line": float, "price": int,
         "open_line": float, "move": float, "units": float, "away_score": int, "home_score": int,
         "profit": float, "close_line": float, "close_price": int, "model_edge": float, "predicted": float}


def load(path=None) -> list[Paper]:
    path = path or C.SHADOW_LEDGER
    if not path.exists():
        return []
    out = []
    with path.open() as f:
        for row in csv.DictReader(f):
            kw = {}
            for k in FIELDS:
                v = row.get(k, "")
                kw[k] = None if v == "" and k in _CAST and k not in ("neutral", "vetoed") else _CAST.get(k, str)(v)
            kw["book"] = espn.book_name(kw["book"])
            out.append(Paper(**kw))
    return out


def save(book: list[Paper], path=None) -> None:
    path = path or C.SHADOW_LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    book = sorted(book, key=lambda p: (p.date, p.tipoff, p.shadow_id))
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for p in book:
            w.writerow({k: ("" if v is None else v) for k, v in asdict(p).items()})


# --- live: post, lock, grade --------------------------------------------------------

def _ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def _state(ls: dict | None) -> dict:
    ls = ls or {}
    return {k: ls.get(k) for k in ("home_spread", "home_price", "away_price", "total", "over_price", "under_price")}


def _profiles() -> dict[str, dict]:
    """Today's team profiles (Data's ratings.json: four factors, power rank, games)."""
    try:
        doc = json.loads(C.RATINGS.read_text())
    except (OSError, ValueError):
        return {}
    return doc.get("teams") or {}


def _scaled(rec: dict, cal: dict, key: str, scale: str) -> float | None:
    v, k = (rec.get("proj") or {}).get(key), cal.get(scale)
    return None if v is None or k is None else v * k


def _at_open(first: dict, bo: dict, market: str) -> bool:
    k = "home_spread" if market == "spread" else "total"
    return bo.get(k) is not None and first.get(k) == bo[k]


def standing(lines: dict, market: str, now: float) -> bool:
    """Can the first quote still be taken: seen in the last OPEN_POST_MINUTES, number and prices unmoved?"""
    first, last = lines["first"], lines.get("latest") or lines["first"]
    keys = ("home_spread", "home_price", "away_price") if market == "spread" else ("total", "over_price", "under_price")
    return (now - _ts(first["at"]) <= C.OPEN_POST_MINUTES * 60) and all(first.get(k) == last.get(k) for k in keys)


def fires(snap: dict, rules: list[Rule], skip=lambda rec, rule: False, teams: Teams | None = None,
          at: str | None = None, profiles: dict | None = None, early: bool = False):
    """Yield (game record, rule, view, side, opened) for each rule that fires on today's slate
    right now. Open rules fire while the first quote we saw is `standing` (an open_only rule only
    when that quote is the book's opener); first rules at the latest line in the run that creates the
    day's snapshot; pregame and close rules within PREGAME_MINUTES of tip at the latest line. Nothing fires after tip. `early` lets
    pregame and close rules fire before that window, for `expected`. `skip(rec, rule)` drops a pair before
    any work (already posted). Shared by the shadow book and the desk's rule picks."""
    from quant.model import calibrated, rules_view  # upstream (Model); imported here to keep module import light
    from quant.model.memory import market_memory
    snap = rules_view(snap)  # rules read the projection they were tested on
    past = {}  # {market: the day's market memory}, once a rule needs it
    now = _ts(at or slate.now())
    teams = teams or season_teams(snap["season"], snap["date"])
    profiles = _profiles() if profiles is None else profiles
    rscores = rubric_scores(profiles) if profiles else {}
    cal = snap.get("calibration") or {}
    for rec in snap["games"].values():
        lines = rec.get("lines") or {}
        if rec.get("status") != "STATUS_SCHEDULED" or not lines.get("first") or not rec.get("tipoff"):
            continue
        tip = _ts(rec["tipoff"])
        if now >= tip:
            continue
        proj = calibrated(rec, cal) if rec.get("proj") and cal else None
        opened = _state(lines["first"])
        bo = lines.get("open") or {}
        for k in ("home_spread", "total"):  # the book's own opener, when it has one
            if bo.get(k) is not None:
                opened[k] = bo[k]
        hr, ar = (rec.get("ratings") or {}).get("home") or {}, (rec.get("ratings") or {}).get("away") or {}
        for rule in rules:
            if skip(rec, rule):
                continue
            if rule.entry == "open":
                if not standing(lines, rule.market, now) or (rule.open_only and not _at_open(lines["first"], bo, rule.market)):
                    continue
                state = lines["first"]
            elif rule.entry == "first":
                if not snap.get("created") or now - _ts(snap["created"]) > C.OPEN_POST_MINUTES * 60:
                    continue
                state = lines.get("latest") or lines["first"]
            elif early or now >= tip - C.PREGAME_MINUTES * 60:
                state = lines.get("latest")
            else:
                continue
            mkt = recent = None
            if rule.market_memory:
                if rule.market not in past:
                    past[rule.market] = market_memory(snap["date"], rule.market)
                mkt, recent = past[rule.market](rec["home"], rec["away"], rec["neutral"])
            g = view(day=snap["date"], game_id=rec["id"], home=rec["home"], away=rec["away"],
                     neutral=rec["neutral"], entry=_state(state), opened=opened,
                     m=proj.margin if proj else None, t=proj.total if proj else None,
                     h=teams.context(rec["home"]), a=teams.context(rec["away"]),
                     h_conf=hr.get("conf") or teams.conf.get(rec["home"], ""),
                     a_conf=ar.get("conf") or teams.conf.get(rec["away"], ""),
                     rubric=rubric_view(profiles, rscores, rec["home"], rec["away"]),
                     minor_post=(rec.get("proj") or {}).get("minor_post", False),
                     m_eff=_scaled(rec, cal, "eff_margin", "eff_spread_scale"), t_eff=_scaled(rec, cal, "eff_total", "eff_total_scale"),
                     mkt=mkt, recent=recent)
            side = fire(rule, g)
            if side is not None:
                yield rec, rule, g, side, opened


def model_edge(snap: dict, rec: dict, market: str, side: str, line: float) -> float | None:
    """Points the calibrated projection sits toward `side` from the number bet. No rule reads it: it is
    recorded so forward bets can say whether agreement matters (lab/findings/2026-12-22-agreement.md)."""
    from quant.model import calibrated, rules_view
    snap = rules_view(snap)
    rec = snap["games"].get(rec["id"], rec)
    if not rec.get("proj") or not snap.get("calibration"):
        return None
    p = calibrated(rec, snap["calibration"])
    return round({"home": line + p.margin, "away": line - p.margin, "over": p.total - line, "under": line - p.total}[side], 2)


def predicted(rule: Rule, g: dict, side: str) -> float | None:
    """The return after the cut `rule` expects from this bet, if it is one that predicts the line move."""
    best = getattr(rule.pick, "best", lambda _: None)(g)
    return round(best[1], 4) if best and best[0] == side else None


def post(snap: dict, book: list[Paper], teams: Teams | None = None, at: str | None = None,
         profiles: dict | None = None, control: bool = False) -> list[Paper]:
    """New paper picks for today's slate: every rule in RULES that fires (`fires`), once per game. `control`: what the
    dropped rules would have bet instead, kept apart in EVALUATOR_CONTROL to check that dropping them was right."""
    at = at or slate.now()
    taken, ids = already(snap, book), {p.shadow_id for p in book}
    new = []
    for rec, rule, g, side, opened in fires(snap, [r for r in RULES if (r.status == "retired") == control], lambda rec, rule: f"{rec['id']}-{rule.id}" in taken,
                                            teams, at, profiles):
        sid = f"{rec['id']}-{rule.id}"
        mv = move_against(g, rule.market, side)
        taken.add(sid)
        new.append(Paper(
            shadow_id=f"{sid}-{snap['date']}" if sid in ids else sid, rule=rule.id, date=snap["date"], posted_at=at,
            entry_at=rec["lines"]["first"]["at"] if rule.entry == "open" else at, tipoff=rec["tipoff"],
            game_id=rec["id"], away=rec["away"], home=rec["home"], neutral=bool(rec["neutral"]),
            market=rule.market, side=side, entry=rule.entry, line=side_line(g["line"], rule.market, side),
            price=side_price(g["line"], side) or C.DEFAULT_PRICE, book=(rec.get("lines") or {}).get("book", ""),
            open_line=side_line(opened, rule.market, side), move=mv, vetoed=vetoed(mv, rule.market),
            model_edge=model_edge(snap, rec, rule.market, side, side_line(g["line"], rule.market, side)),
            predicted=predicted(rule, g, side)))
    return new


def already(snap: dict, book: list[Paper]) -> set[str]:
    """What the rules have bet on this day's games. A postponed game keeps its ESPN id when it moves to a new day; the
    bet on the old day ends void and must not keep the rules off the game that is played."""
    return {f"{p.game_id}-{p.rule}" for p in book if p.date == snap["date"]}


def expected(snap: dict | None, book: list[Paper]) -> list[dict]:
    """The bets still to come today: what the pregame and close rules would bet if their game kept its
    current line. Display only, never written to the ledger; the line can move and the bet with it."""
    if not snap or not snap.get("games"):
        return []
    taken = already(snap, book)
    waiting = [r for r in RULES if r.entry in ("pregame", "close") and r.status != "retired"]
    return [{"date": snap["date"], "game_id": rec["id"], "rule": rule.id, "market": rule.market, "side": side, "entry": rule.entry,
             "line": side_line(g["line"], rule.market, side), "price": side_price(g["line"], side) or C.DEFAULT_PRICE}
            for rec, rule, g, side, _ in fires(snap, waiting, lambda rec, rule: f"{rec['id']}-{rule.id}" in taken, early=True)]


def settle(book: list[Paper], snapshots: dict[str, dict], today: date) -> int:
    """Record the close and grade finished games, as picker.settle does for real picks."""
    n = 0
    for p in book:
        if p.result != "pending":
            continue
        rec = (snapshots.get(p.date) or {}).get("games", {}).get(p.game_id)
        if rec is None:
            if date.fromisoformat(p.date) < today - timedelta(days=C.VOID_AFTER_DAYS):
                p.settle("void")  # bet at the opener, then the game left the schedule
                n += 1
            continue
        lt = (rec.get("lines") or {}).get("latest") or {}
        p.close_line = side_line(_state(lt), p.market, p.side)
        p.close_price = lt.get(f"{p.side}_price")
        res = rec.get("result")
        if res:
            p.settle(markets.grade(p.market, p.side, p.line, res["home_score"], res["away_score"]),
                     res["home_score"], res["away_score"])
            n += 1
        elif date.fromisoformat(p.date) < today - timedelta(days=C.VOID_AFTER_DAYS):
            p.settle("void")
            n += 1
    return n


def update(snap: dict | None, today: date, log: dict[str, dict] | None = None) -> tuple[int, int, list[str]]:
    """The pipeline's one call: post today's paper picks, grade pending ones, check every grade against the game log
    (`ledger.recheck`), save. Runs even while PICKS_PAUSED is set. Returns (posted, settled, grades corrected)."""
    book, control = load(), load(C.EVALUATOR_CONTROL)
    live = bool(snap and snap.get("games"))
    new = post(snap, book) if live else []
    unseen = post(snap, book + control, control=True) if live else []
    out = len(new), *_close(book + new, snap, today, log, C.SHADOW_LEDGER)
    if control or unseen:
        _close(control + unseen, snap, today, log, C.EVALUATOR_CONTROL)
    return out


def _close(book: list[Paper], snap: dict | None, today: date, log: dict | None, path) -> tuple[int, list[str]]:
    """Grade, check and save one ledger."""
    pending = {p.date for p in book if p.result == "pending"}
    snaps = {d: (snap if snap and snap["date"] == d else slate.load(date.fromisoformat(d))) for d in pending}
    n = settle(book, snaps, today)
    fill_entry_at(book)
    fixed = ledger.recheck(book, log or {})
    save(book, path)
    return n, fixed


def fill_entry_at(book: list[Paper]) -> None:
    """Rows written before the `entry_at` column (2026-12-22): when their quote was first seen, from
    the snapshot. Open and first entries used `lines.first`; the rest used the posting run's line."""
    snaps = {}
    for p in book:
        if p.entry_at:
            continue
        if p.date not in snaps:
            snaps[p.date] = (slate.load(date.fromisoformat(p.date)) or {}).get("games", {})
        first = ((snaps[p.date].get(p.game_id) or {}).get("lines") or {}).get("first") or {}
        p.entry_at = first.get("at") or p.posted_at if p.entry in ("open", "first") else p.posted_at


def post_openers(snap: dict) -> int:
    """`quant lines`' one call: paper bets on openers that just posted (snapshots.evening_snapshot).
    Touches the ledger only when a rule fires."""
    book = load()
    new = post(snap, book)
    if new:
        save(book + new)
    control = load(C.EVALUATOR_CONTROL)
    unseen = post(snap, book + control, control=True)
    if unseen:
        save(control + unseen, C.EVALUATOR_CONTROL)
    return len(new)


# --- the card -------------------------------------------------------------------------

def card(book: list[Paper]) -> list[Paper]:
    """The few paper bets one bankroll would make: CARD_RULES only, bets written while their quote stood,
    one a game and market, the first MAX_PLAYS_PER_DAY a day to appear (picker.rule_picks takes real
    ones the same way). The rest of the book is a test of every rule, not a set of bets to follow."""
    rank = {r: i for i, r in enumerate(C.CARD_RULES)}
    out, seen, day = [], set(), defaultdict(int)
    for p in sorted((p for p in book if p.rule in rank and not p.late),
                    key=lambda p: (p.date, p.posted_at, rank[p.rule], p.tipoff, p.shadow_id)):
        if (p.game_id, p.market) in seen or day[p.date] >= C.MAX_PLAYS_PER_DAY:
            continue
        seen.add((p.game_id, p.market))
        day[p.date] += 1
        out.append(p)
    return out


# --- the report ------------------------------------------------------------------------

def stats(bets: list[dict]) -> dict:
    """n/w/l/p, units and ROI at the real prices, then CLV and what it was worth (`Paper.worth`), each
    a mean and 95% interval, and how many bets beat, tied or lost to the close. Each bet: {result: W|L|P, profit, clv, worth}."""
    g = [b for b in bets if b["result"] in ("W", "L", "P")]
    w = sum(b["result"] == "W" for b in g)
    l = sum(b["result"] == "L" for b in g)
    units = sum(b["profit"] or 0 for b in g)
    risked = sum(1 for b in g if b["result"] != "P")
    c = [b["clv"] for b in g if b.get("clv") is not None]
    m = st.mean(c) if c else None
    half = 1.96 * st.stdev(c) / math.sqrt(len(c)) if len(c) > 1 else None
    v = [b["worth"] for b in g if b.get("worth") is not None]
    vm = st.mean(v) if v else None
    vh = 1.96 * st.stdev(v) / math.sqrt(len(v)) if len(v) > 1 else None
    r = lambda x, k=3: None if x is None else round(x, k)
    return {"n": len(g), "w": w, "l": l, "p": len(g) - w - l, "units": r(units, 2),
            "roi": r(units / risked) if risked else None, "win": r(w / (w + l)) if w + l else None,
            "clv_n": len(c), "clv_mean": r(m, 2), "clv_lo": r(m - half, 2) if half is not None else None,
            "clv_hi": r(m + half, 2) if half is not None else None,
            "beat": sum(x > 0 for x in c), "tied": sum(x == 0 for x in c), "behind": sum(x < 0 for x in c),
            "worth": r(vm, 4), "worth_lo": r(vm - vh, 4) if vh is not None else None,
            "worth_hi": r(vm + vh, 4) if vh is not None else None}


def history(replay: dict | None) -> str:
    """What past seasons say about a rule. They can block one, never promote it.
      failed: SHADOW_HISTORY_SEASONS+ replay seasons, and no profit over all of them together
              or over the ones after the rule was found (`holdout`, when there are any)
      held:   that many seasons, and a profit on both
      short:  fewer seasons (every opener rule: ESPN has no openers before 2026), so the
              forward bar is SHADOW_PROMOTE_SHORT"""
    n = sum(1 for x in ((replay or {}).get("by_season") or {}).values() if x["n"])
    if n < C.SHADOW_HISTORY_SEASONS:
        return "short"
    since = replay.get("holdout") or {}
    ok = (replay["roi"] or 0) > 0 and (not since.get("n") or (since["roi"] or 0) > 0)
    return "held" if ok else "failed"


def _surely_up(mean: float | None, lo: float | None) -> bool:
    """Is a mean above 0 by SHADOW_PROMOTE_Z standard errors? `lo` is `stats`' 95% bound, 1.96 of them down."""
    return lo is not None and mean - (mean - lo) * C.SHADOW_PROMOTE_Z / 1.96 > 0


def sharpness(s: dict, entry: str, clv_ok: bool) -> str:
    """How a rule stands against the closing line, the test a sharp bettor is held to. Forward bets only.
      sharp:    passed the closing-line half of the bar (`promotion`): the moves surely pay the cut
      leaning:  worth more than the cut on average, not yet surely
      short:    the line moves its way, by less than the cut
      against:  the line doesn't move its way
      few:      under SHARP_MIN bets with a close, whatever they show
      na:       bets the close itself, so there is no later number to beat"""
    if entry == "close":
        return "na"
    if s["clv_n"] < C.SHARP_MIN:
        return "few"
    return "sharp" if clv_ok else "leaning" if (s["worth"] or 0) > 0 else "short" if s["clv_mean"] > 0 else "against"


def promotion(s: dict, entry: str, past: str) -> dict:
    """The objective bar (lab/findings/2026-12-19-shadow-book.md), judged on forward shadow bets only
    (the replay's holdout has been looked at, so it can't promote anything).
      clv:   CLV 99% interval (SHADOW_PROMOTE_Z) above 0 on clv_n+ bets, and so is the interval of what those moves are
             worth after the book's cut (`worth`): a line can move our way and still not pay
      roi:   ROI > 0 at the real prices on roi_n+ bets. A rule that bets the close has no CLV check,
             so its profit must also pass `units_min`: SHADOW_CLOSE_SE standard errors of the
             units a break-even bettor would show after that many bets at -110
      ready: roi, and clv too unless the rule bets the close (where CLV is 0 by construction),
             and `past` (see history) isn't "failed"
    clv_n and roi_n are SHADOW_PROMOTE's, or SHADOW_PROMOTE_SHORT's for a rule with a short history.
      sharp: `sharpness`
    watch -> candidate on clv, or on roi unless the closing line says those wins were luck (`sharp` short or against),
    and never when history failed; candidate -> live only by a PR that cites `ready`."""
    need = C.SHADOW_PROMOTE_SHORT if past == "short" else C.SHADOW_PROMOTE
    clv_ok = s["clv_n"] >= need["clv_n"] and _surely_up(s["clv_mean"], s["clv_lo"]) and _surely_up(s["worth"], s["worth_lo"])
    units_min = None
    if entry == "close":
        units_min = round(C.SHADOW_CLOSE_SE * math.sqrt(100 / 110 * max(s["n"], need["roi_n"])), 1)
    roi_ok = s["n"] >= need["roi_n"] and (s["roi"] or 0) > 0 and (units_min is None or s["units"] > units_min)
    return {"clv": clv_ok, "roi": roi_ok, "sharp": sharpness(s, entry, clv_ok), "history": past, **need, "units_min": units_min,
            "ready": roi_ok and (clv_ok or entry == "close") and past != "failed"}


def earned(bar: dict) -> bool:
    """May this forward record move a rule from watch to candidate? A profit the closing line disagrees with doesn't."""
    return (bar["clv"] or (bar["roi"] and bar["sharp"] not in ("short", "against"))) and bar["history"] != "failed"


def desk_sharp(book: list[Paper]) -> dict:
    """The whole desk against the closing line: every bet once however many rules made it (the first posted speaks
    for them all, as `distinct` in web/js/rules.js), leaving out late bets and rules that bet the close itself."""
    seen, bets = set(), []
    for p in sorted(book, key=lambda p: p.posted_at):
        k = (p.date, p.game_id, p.market, p.side)
        if p.late or p.result not in ("W", "L", "P") or p.entry == "close" or k in seen:
            continue
        seen.add(k)
        bets.append((p.market, {"result": p.result, "profit": p.profit, "clv": p.clv, "worth": p.worth}))
    return {"min": C.SHARP_MIN, "all": stats([b for _, b in bets]), **{m: stats([b for x, b in bets if x == m]) for m in ("spread", "total")}}


def confidence(book: list[Paper]) -> dict:
    """The record of the bets we trust most (`Paper.confident`), and what the same definition did in past seasons
    (`python -m lab.studies.confidence --publish`; null where nothing has been shown to work yet)."""
    bets = [(p.market, {"result": p.result, "profit": p.profit, "clv": p.clv, "worth": p.worth}) for p in book if p.confident]
    past = json.loads(C.CONFIDENT_PAST.read_text()) if C.CONFIDENT_PAST.exists() else None
    return {"cut": C.CONFIDENT_CUT, "rules": list(C.CONFIDENT_RULES), "since": C.CONFIDENT_SINCE, "min": C.SHARP_MIN, "past": past,
            "all": stats([b for _, b in bets]), **{m: stats([b for x, b in bets if x == m]) for m in ("spread", "total")}}


def opener_share(today: date, days: int = 7) -> dict:
    """How often our first look was still DraftKings' opener over the last `days` slates: the
    open_only rules can only fire on those games, so this is what opener capture (#28) moves."""
    n = {"spread": [0, 0], "total": [0, 0]}
    for k in range(days):
        snap = slate.load(today - timedelta(days=k)) or {}
        for rec in (snap.get("games") or {}).values():
            ls = rec.get("lines") or {}
            first, bo = ls.get("first") or {}, ls.get("open") or {}
            for m, key in (("spread", "home_spread"), ("total", "total")):
                if first.get(key) is not None and bo.get(key) is not None:
                    n[m][0] += first[key] == bo[key]
                    n[m][1] += 1
    return {"days": days, **{m: {"n": t, "at_open": round(a / t, 3) if t else None} for m, (a, t) in n.items()}}


def readiness(rules: list[dict], book: list[Paper], today: date) -> dict:
    """The go-live view for each candidate (or live) rule: forward bets so far, forward CLV and
    ROI, how far it is from its promotion bar (`bar.clv_n`, `bar.roi_n`), and when it gets there at its current bet rate.
    The ETA counts bets only (pending ones count as nearly there); whether CLV and ROI hold is the
    forward record's job. Rate: the replay's bets per week in each calendar month
    (`replay.per_week_by_month`, so a Nov-Dec rule stops in January), scaled once the rule has a
    week of forward bets to match its forward pace (`rate_from` "forward"), before that by the share
    of first looks still at the opener (`opener_share`) for an open_only rule (`rate_from` "replay"). Real money also needs the owner's PR adding the id to LIVE_RULES and
    PICKS_PAUSED False (lab/findings/2026-12-19-edge-rules.md, "Go-live checklist")."""
    end = date(gamelog.season_for(today), *C.SEASON_LAST_DAY)
    posted = defaultdict(list)
    for p in book:
        if p.result != "void" and not p.late:
            posted[p.rule].append(p)
    opener = opener_share(today)
    out = []
    for r in rules:
        if r["status"] not in ("candidate", "live"):
            continue
        ps, s = posted[r["id"]], r["live"]
        first = min((p.date for p in ps), default=None)
        days = (today - date.fromisoformat(first)).days + 1 if first else 0
        by_month = {int(m): w / 7 for m, w in ((r["replay"] or {}).get("per_week_by_month") or {}).items()}
        span = [today - timedelta(days=k) for k in range(days)]
        expect = sum(by_month.get(d.month, 0.0) for d in span)  # replay bets over the forward window
        if days >= 7 and expect:
            scale, source = len(ps) / expect, "forward"
        else:
            scale, source = (opener[r["market"]]["at_open"] or 0.0) if r["open_only"] else 1.0, "replay"
        per_day = lambda d: by_month.get(d.month, 0.0) * scale  # noqa: E731
        rate = 7 * per_day(today)
        pending = sum(p.result == "pending" for p in ps)
        need = {"clv": max(0, r["bar"]["clv_n"] - s["clv_n"]), "roi": max(0, r["bar"]["roi_n"] - s["n"])}

        def eta(k):
            left, d = max(0, need[k] - pending), today
            while left > 0 and d < today + timedelta(days=400):  # rolls into next season if need be
                d += timedelta(days=1)
                left -= per_day(d)
            return None if left > 0 else d.isoformat()
        etas = {"clv": eta("clv"), "roi": eta("roi")}
        keys = ("roi",) if r["entry"] == "close" else ("clv", "roi")
        ready = None if r["bar"]["history"] == "failed" or any(etas[k] is None for k in keys) else max(etas[k] for k in keys)
        out.append({"id": r["id"], "market": r["market"], "entry": r["entry"], "status": r["status"],
                    "listed": r["id"] in C.LIVE_RULES, "posted": len(ps), "pending": pending, "first_posted": first,
                    "per_week": round(rate, 1), "rate_from": source, "n": s["n"], "units": s["units"], "roi": s["roi"], "win": s["win"],
                    "clv_n": s["clv_n"], "clv_mean": s["clv_mean"], "clv_lo": s["clv_lo"], "clv_hi": s["clv_hi"], "worth": s["worth"], "worth_lo": s["worth_lo"], "worth_hi": s["worth_hi"],
                    "bar": r["bar"], "need": need, "eta": {**etas, "ready": ready},
                    "after_season": ready is None or ready > end.isoformat()})
    return {"asof": today.isoformat(), "picks_paused": C.PICKS_PAUSED, "live_rules": list(C.LIVE_RULES),
            "season_end": end.isoformat(), "opener": opener, "rules": out}


def report() -> dict:
    """The shadow book for the dashboard: per-rule live and replay stats, every paper pick, and
    the go-live readiness of each candidate rule."""
    book = load()
    replay = json.loads(C.SHADOW_REPLAY.read_text()) if C.SHADOW_REPLAY.exists() else {}
    by_rule, late = defaultdict(list), defaultdict(list)
    for p in book:
        (late if p.late else by_rule)[p.rule].append({"result": p.result, "profit": p.profit, "clv": p.clv, "worth": p.worth, "vetoed": p.vetoed})
    rules = []
    for r in RULES:
        live = stats(by_rule[r.id])
        past = (replay.get("rules") or {}).get(r.id)
        bar = promotion(live, r.entry, history(past))
        status = (r.status if r.status in ("live", "retired") else
                  "candidate" if r.status == "candidate" or earned(bar) else "watch")
        rules.append({"id": r.id, "name": r.name, "exact": r.exact, "market": r.market, "entry": r.entry, "source": r.source,
                      "explore": r.explore, "evidence": r.evidence, "open_only": r.open_only, "status": status, "bar": bar, "live": live,
                      "live_late": stats(late[r.id]),
                      "live_kept": stats([b for b in by_rule[r.id] if not b["vetoed"]]),
                      "replay": past})
    on_card = {p.shadow_id for p in card(book)}
    picks = [{"date": p.date, "game_id": p.game_id, "matchup": p.matchup, "rule": p.rule, "market": p.market, "card": p.shadow_id in on_card,
              "side": p.side, "entry": p.entry, "line": p.line, "price": p.price, "posted_at": p.posted_at,
              "entry_at": p.entry_at, "late": p.late,
              "tipoff": p.tipoff, "open_line": p.open_line, "move": p.move, "vetoed": p.vetoed,
              "close_line": p.close_line, "close_price": p.close_price, "model_edge": p.model_edge, "predicted": p.predicted, "confident": p.confident,
              "clv": None if p.clv is None else round(p.clv, 2), "worth": None if p.worth is None else round(p.worth, 4),
              "result": p.result, "profit": p.profit}
             for p in sorted(book, key=lambda p: (p.date, p.tipoff, p.shadow_id), reverse=True)]
    updated = slate.now()
    today = datetime.fromisoformat(updated.replace("Z", "+00:00")).astimezone(ZoneInfo(C.TIMEZONE)).date()
    try:
        ahead = expected(slate.load(today), book)
    except Exception as e:  # noqa: BLE001 - a preview must not take the record down with it
        print(f"::warning::expected paper bets failed: {e}", flush=True)
        ahead = []
    try:
        from quant.betting import evaluator
        verdicts = evaluator.current(today)
    except Exception as e:  # noqa: BLE001 - the same
        print(f"::warning::evaluator report failed: {e}", flush=True)
        verdicts = None
    return {"updated": updated, "veto_move": C.SHADOW_VETO_MOVE, "worth_fair": list(C.WORTH_FAIR), "promote": C.SHADOW_PROMOTE,
            "promote_short": C.SHADOW_PROMOTE_SHORT, "history_seasons": C.SHADOW_HISTORY_SEASONS,
            "replay_made": replay.get("made"), "sharp": desk_sharp(book), "confidence": confidence(book), "rules": rules, "readiness": readiness(rules, book, today),
            "card": {"rules": list(C.CARD_RULES), "per_day": C.MAX_PLAYS_PER_DAY},
            "expected": ahead, "picks": picks, "evaluator": verdicts}
