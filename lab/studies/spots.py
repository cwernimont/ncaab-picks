"""Shared engine for situational and market-behavior studies.

Builds one row per game with schedule context for both teams, known before tip
(rest, games in the last days, road trips, last result, revenge, next opponent),
plus the book's numbers. Then grades "spots": a spot picks out games (and, for
spread spots, one team in them); the study decides on EXPLORE seasons whether to
back or fade that team (or bet over/under), and grades that one fixed choice on
the later seasons it never saw.

Context comes from every D1-vs-D1 game in data/games (lines or not), processed a
day at a time so nothing from the same day or later leaks in. Games against
non-D1 teams are not in the log, so rest is slightly overstated for a few teams.

    from lab.studies.spots import games, Spot, run
Used by lab/studies/situations.py and lab/studies/market_behavior.py.
"""
import csv
import math
import pickle
import statistics as st
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Callable

from lab import lines
from quant.data import gamelog

from lab.features import OUT

BREAK_EVEN = 110 / 210
ALL_SEASONS = range(2015, 2028)


def _team_state():
    return {"hist": [], "margins": [], "tpm": 0, "tpa": 0}


def _strength(t) -> float | None:
    m = t["margins"]
    return st.mean(m) if len(m) >= 5 else None


def _side(r, s, o, teams, d, schedule, meetings, idx) -> dict:
    """Context for side s ('h' or 'a') of game r on day d, from state before d."""
    me, opp = r["home" if s == "h" else "away"], r["away" if s == "h" else "home"]
    t = teams[me]
    hist = t["hist"]
    venue = 0 if r["neutral"] else (1 if s == "h" else -1)
    c = {"venue": venue, "g": len(hist), "strength": _strength(t), "opp_strength": _strength(teams[opp])}
    last = hist[-1] if hist else None
    c["rest"] = (d - last["date"]).days if last else None
    c["g4"] = sum((d - g["date"]).days <= 4 for g in hist)  # games in the 4 days before
    c["g7"] = sum((d - g["date"]).days <= 7 for g in hist)
    rb = 0
    for g in reversed(hist):
        if g["venue"] == 1:
            break
        rb += 1
    c["road_before"] = rb  # straight games away from home before this one
    hb = 0
    for g in reversed(hist):
        if g["venue"] != 1:
            break
        hb += 1
    c["home_before"] = hb
    if last:
        c.update(last_margin=last["margin"], last_ot=last["ot"], last_cover=last["cover"],
                 last_spread=last["spread"], last_over=last["over"], last_venue=last["venue"],
                 last_lead=last["lead"], last_opp_lead=last["opp_lead"], last_tech=last["tech"],
                 last_pf_diff=last["pf_diff"], last_opp_strength=last["opp_strength"],
                 last_tp_luck=last["tp_luck"], last_opp_tp_luck=last["opp_tp_luck"],
                 last_ft_luck=last["ft_luck"])
        c["last_upset_win"] = int(last["spread"] is not None and last["spread"] >= 7 and last["margin"] > 0)
        c["last_upset_loss"] = int(last["spread"] is not None and last["spread"] <= -7 and last["margin"] < 0)
        c["last_blew_lead"] = int(last["lead"] is not None and last["lead"] >= 15 and last["margin"] < 0)
        c["last_comeback"] = int(last["opp_lead"] is not None and last["opp_lead"] >= 15 and last["margin"] > 0)
    if len(hist) >= 2:
        c["last2_cover"] = sum((g["cover"] or 0) for g in hist[-2:])
    if len(hist) >= 3:
        covs = [g["cover"] for g in hist[-3:] if g["cover"] is not None]
        c["last3_cover"] = sum(covs) if len(covs) == 3 else None
        c["last3_over"] = (sum(g["over"] for g in hist[-3:]) if all(g["over"] is not None for g in hist[-3:])
                           else None)
    streak = 0
    for g in reversed(hist):
        w = 1 if g["margin"] > 0 else -1
        if streak == 0 or (streak > 0) == (w > 0):
            streak += w
        else:
            break
    c["streak"] = streak
    ats = 0
    for g in reversed(hist):
        cv = g["cover"]
        w = 0 if cv is None or cv == 0 else (1 if cv > 0 else -1)
        if w == 0:
            break
        if ats == 0 or (ats > 0) == (w > 0):
            ats += w
        else:
            break
    c["ats_streak"] = ats
    prev = meetings.get((me, opp), [])
    c["meeting"] = len(prev) + 1
    c["prev_meet_margin"] = prev[-1]["margin"] if prev else None
    c["prev_meet_venue"] = prev[-1]["venue"] if prev else None
    c["prev_meet_cover"] = prev[-1]["cover"] if prev else None
    c["prev_meet_over"] = prev[-1]["over"] if prev else None
    nxt = schedule[me][idx[me] + 1] if idx[me] + 1 < len(schedule[me]) else None
    if nxt:
        nd, nopp, nvenue = nxt
        c["days_to_next"] = (nd - d).days
        c["next_opp_strength"] = _strength(teams[nopp])
        c["next_venue"] = nvenue
        c["next_opp"] = nopp
    return c


def season_games(season: int) -> list[dict]:
    # flagged lines (lab/lines.py) are blanked up front: no bet on them and no ATS history from them
    rows = sorted((lines.clean(r) for r in gamelog.load(season)), key=lambda r: (r["date"], r["game_id"]))
    if not rows:
        return []
    first = date.fromisoformat(rows[0]["date"])
    schedule = defaultdict(list)  # team -> [(date, opp, venue)] in order (known in advance)
    for r in rows:
        d = date.fromisoformat(r["date"])
        v = 0 if r["neutral"] else 1
        schedule[r["home"]].append((d, r["away"], v))
        schedule[r["away"]].append((d, r["home"], -v))
    idx = defaultdict(int)
    teams = defaultdict(_team_state)
    meetings = defaultdict(list)
    by_day = defaultdict(list)
    for r in rows:
        by_day[r["date"]].append(r)
    slate = {k: len(v) for k, v in by_day.items()}
    out = []
    for day in sorted(by_day):
        d = date.fromisoformat(day)
        todays = by_day[day]
        ctx = []
        for r in todays:
            g = {"season": season, "date": day, "game_id": r["game_id"], "home": r["home"], "away": r["away"],
                 "neutral": r["neutral"], "conf_game": r["conf_game"], "month": d.month, "weekday": d.weekday(),
                 "season_day": (d - first).days, "slate": slate[day], "ot": r["periods"] > 2,
                 "margin": r["h_pts"] - r["a_pts"], "points": r["h_pts"] + r["a_pts"]}
            for k in gamelog.LINES:
                g[k] = r[k]
            g["book"], g["line_flag"] = r["book"], r["line_flag"]
            g["h"] = _side(r, "h", "a", teams, d, schedule, meetings, idx)
            g["a"] = _side(r, "a", "h", teams, d, schedule, meetings, idx)
            ctx.append((r, g))
            out.append(g)
        for r, g in ctx:  # update state after the whole day
            margin, cs, ct = g["margin"], r["close_spread"], r["close_total"]
            over = g["points"] - ct if ct is not None else None
            for s, o, me, opp in (("h", "a", r["home"], r["away"]), ("a", "h", r["away"], r["home"])):
                t = teams[me]
                sign = 1 if s == "h" else -1
                m = sign * margin
                spread = (sign * cs) if cs is not None else None  # team's own spread (+ = dog)
                cover = (m + spread) if spread is not None else None
                exp_tp = t["tpm"] / t["tpa"] if t["tpa"] > 50 else 0.34
                tp_luck = r[f"{s}_tpm"] - r[f"{s}_tpa"] * exp_tp
                ot_ = teams[opp]
                exp_otp = ot_["tpm"] / ot_["tpa"] if ot_["tpa"] > 50 else 0.34
                ft_luck = r[f"{s}_ftm"] - 0.70 * r[f"{s}_fta"]
                pf, opf = r.get(f"{s}_pf"), r.get(f"{o}_pf")
                entry = {"date": d, "venue": g[s]["venue"], "margin": m, "ot": int(g["ot"]), "cover": cover,
                         "spread": spread, "over": over, "lead": r.get(f"{s}_lead"), "opp_lead": r.get(f"{o}_lead"),
                         "tech": r.get(f"{s}_tech"), "pf_diff": (pf - opf) if pf is not None and opf is not None else None,
                         "opp_strength": g[s]["opp_strength"], "tp_luck": tp_luck,
                         "opp_tp_luck": r[f"{o}_tpm"] - r[f"{o}_tpa"] * exp_otp, "ft_luck": ft_luck}
                t["hist"].append(entry)
                t["margins"].append(m)
                t["tpm"] += r[f"{s}_tpm"]
                t["tpa"] += r[f"{s}_tpa"]
                meetings[(me, opp)].append({"margin": m, "venue": g[s]["venue"], "cover": cover, "over": over})
                idx[me] += 1
    return out


def games(seasons=ALL_SEASONS, refresh=False) -> list[dict]:
    """Every game with context, cached in lab/out/spots.pkl (rebuilt when a log is newer)."""
    seasons = list(seasons)
    OUT.mkdir(exist_ok=True)
    cache = OUT / "spots.pkl"
    logs = [gamelog.path(s) for s in seasons if gamelog.path(s).exists()]
    if not refresh and cache.exists() and logs and cache.stat().st_mtime > max(p.stat().st_mtime for p in logs):
        rows = pickle.loads(cache.read_bytes())
        if {r["season"] for r in rows} >= {int(p.stem) for p in logs}:
            return [r for r in rows if r["season"] in seasons]
    rows = [g for s in seasons for g in season_games(s)]
    cache.write_bytes(pickle.dumps(rows))
    return rows


# ---------- grading ----------

def payout(price: float | None) -> float:
    """Profit per 1 unit risked at American odds (-110 when missing)."""
    p = price if price else -110.0
    return 100 / -p if p < 0 else p / 100


def bet(g: dict, market: str, side: str, line: str = "close") -> dict | None:
    """Grade one bet. side: 'h'/'a' for spreads, 'o'/'u' for totals. line: 'close' or 'open'."""
    if market == "spread":
        L = g[f"{line}_spread"]
        if L is None:
            return None
        v = (g["margin"] + L) * (1 if side == "h" else -1)
        price = g[f"{line}_{'home' if side == 'h' else 'away'}_price"]
        clv = None
        if line == "open" and g["close_spread"] is not None:
            clv = (L - g["close_spread"]) * (1 if side == "h" else -1)
    else:
        L = g[f"{line}_total"]
        if L is None:
            return None
        v = (g["points"] - L) * (1 if side == "o" else -1)
        price = g[f"{line}_{'over' if side == 'o' else 'under'}_price"]
        clv = None
        if line == "open" and g["close_total"] is not None:
            clv = (g["close_total"] - L) * (1 if side == "o" else -1)
    if v == 0:
        return None  # push
    return {"win": v > 0, "price": price, "clv": clv, "season": g["season"]}


def summarize(bets: list[dict]) -> dict:
    n = len(bets)
    if not n:
        return {"n": 0, "win": None, "roi": None, "roi_px": None, "clv": None}
    w = sum(b["win"] for b in bets)
    roi = (w * (100 / 110) - (n - w)) / n
    px = [b for b in bets if b["price"]]
    roi_px = (sum(payout(b["price"]) if b["win"] else -1 for b in px) / len(px)) if px else None
    clvs = [b["clv"] for b in bets if b["clv"] is not None]
    return {"n": n, "win": w / n, "roi": roi, "roi_px": roi_px, "clv": st.mean(clvs) if clvs else None}


def p_one_sided(w: float, n: int) -> float:
    """P(at least this win rate | true rate 50%), normal approximation."""
    if not n:
        return 1.0
    z = (w * n - 0.5 * n) / math.sqrt(0.25 * n)
    return math.erfc(z / math.sqrt(2)) / 2


@dataclass
class Spot:
    """A situation. For spreads, pick(g) returns 'h' or 'a' (the team in the spot) or None.
    For totals, pick(g) returns True when the game is in the spot."""
    name: str
    market: str  # 'spread' or 'total'
    pick: Callable
    group: str = ""
    idea: str = ""


def spread_ok(g: dict) -> bool:
    """The closing spread passed the game log's checks (lab/lines.py). Pre-2026 consensus
    closes at neutral sites were often pinned to the wrong team (15-33% by season,
    lab/findings/2026-12-18-situations-and-market.md); the log re-signs and flags those.
    season_games already blanks flagged lines, so this only guards rows built elsewhere."""
    return lines.close_ok(g)


def _bets(spot: Spot, rows, choice, line):
    out = []
    for g in rows:
        if spot.market == "spread" and not spread_ok(g):
            continue
        try:
            p = spot.pick(g)
        except (TypeError, KeyError):
            p = None
        if not p:
            continue
        if spot.market == "spread":
            side = p if choice == "back" else ("a" if p == "h" else "h")
        else:
            side = choice
        b = bet(g, spot.market, side, line)
        if b:
            out.append(b)
    return out


@dataclass
class Split:
    explore: set
    extra: set   # reported separately (e.g. 2023), not used for the choice
    holdout: set
    line: str = "close"


def evaluate(spots: list[Spot], rows: list[dict], split: Split, min_n: int = 60) -> list[dict]:
    """For each spot: choose the side on explore, grade it everywhere. Adds BH q-values over
    every (spot, side) tried."""
    ex = [g for g in rows if g["season"] in split.explore]
    xt = [g for g in rows if g["season"] in split.extra]
    ho = [g for g in rows if g["season"] in split.holdout]
    res = []
    for sp in spots:
        choices = ("back", "fade") if sp.market == "spread" else ("o", "u")
        best = None
        for ch in choices:
            s = summarize(_bets(sp, ex, ch, split.line))
            if s["n"] >= min_n and (best is None or s["win"] > best[1]["win"]):
                best = (ch, s)
        if not best:
            continue
        ch, s = best
        e2 = summarize(_bets(sp, xt, ch, split.line))
        h = summarize(_bets(sp, ho, ch, split.line))
        o = summarize(_bets(sp, ho, ch, "open")) if split.line == "close" else None
        side = {"back": "back team in spot", "fade": "fade team in spot", "o": "over", "u": "under"}[ch]
        res.append({"group": sp.group, "spot": sp.name, "market": sp.market, "bet": side, "idea": sp.idea,
                    "ex_n": s["n"], "ex_win": s["win"], "ex_roi": s["roi"], "p": p_one_sided(s["win"], s["n"]),
                    "x_n": e2["n"], "x_win": e2["win"], "x_roi": e2["roi"],
                    "ho_n": h["n"], "ho_win": h["win"], "ho_roi": h["roi"], "ho_roi_px": h["roi_px"],
                    "ho_clv": h["clv"],
                    "open_n": o["n"] if o else None, "open_win": o["win"] if o else None,
                    "open_roi_px": o["roi_px"] if o else None, "open_clv": o["clv"] if o else None})
    bh(res, tests_per=2)
    for r in res:
        r["label"] = label(r)
    return res


def bh(res: list[dict], tests_per: int = 2) -> None:
    """Benjamini-Hochberg q-values; each spot counts as `tests_per` tests (both sides tried)."""
    m = len(res) * tests_per
    order = sorted(range(len(res)), key=lambda i: res[i]["p"])
    q = 1.0
    for rank in range(len(order), 0, -1):
        i = order[rank - 1]
        q = min(q, res[i]["p"] * m / rank)
        res[i]["q"] = min(1.0, q)


def label(r: dict, thin: int = 100) -> str:
    if r["ex_win"] is None or r["ex_win"] <= BREAK_EVEN:
        return "-"
    if r["ho_n"] < thin:
        return "THIN"
    return "HOLDS" if r["ho_win"] > BREAK_EVEN else "FADES"


def fmt(x, pct=True, w=6):
    if x is None:
        return " " * (w - 1) + "-"
    return f"{x:>{w}.1%}" if pct else f"{x:>+{w}.2f}"


def null_beats(n: int) -> float:
    """Chance a rule with no edge (true 50%) still beats 52.38% over n holdout bets."""
    if not n:
        return 0.0
    z = (BREAK_EVEN - 0.5) / math.sqrt(0.25 / n)
    return math.erfc(z / math.sqrt(2)) / 2


def report(res: list[dict], title: str, csv_name: str) -> None:
    OUT.mkdir(exist_ok=True)
    path = OUT / csv_name
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0]))
        w.writeheader()
        w.writerows(res)
    winners = [r for r in res if r["label"] != "-"]
    holds = [r for r in winners if r["label"] == "HOLDS"]
    graded = [r for r in winners if r["label"] in ("HOLDS", "FADES")]
    luck = sum(null_beats(r["ho_n"]) for r in graded)
    print(f"\n=== {title}: {len(res)} spots x 2 sides = {2 * len(res)} rules tried; "
          f"{len(winners)} beat 52.38% on explore; {len(holds)}/{len(graded)} graded ones also on holdout "
          f"(pure luck would give ~{luck:.1f})   [{path}]")
    print(f"  {'label':<5} {'spot':<44} {'bet':<18} {'explore':>15} {'p':>6} {'q':>5} {'extra':>13} "
          f"{'holdout':>14} {'ROI':>6} {'openCLV':>7}")
    for r in sorted(res, key=lambda r: r["p"]):
        print(f"  {r['label']:<5} {r['spot'][:44]:<44} {r['bet'][:18]:<18} "
              f"{fmt(r['ex_win'])} n={r['ex_n']:<5} {r['p']:6.3f} {r['q']:5.2f} "
              f"{fmt(r['x_win'])} n={r['x_n']:<4} {fmt(r['ho_win'])} n={r['ho_n']:<5} {fmt(r['ho_roi'])} "
              f"{fmt(r['open_clv'] if r['open_clv'] is not None else r['ho_clv'], pct=False, w=7)}")


def pair_scan(spots: list[Spot], rows: list[dict], split: Split, min_n: int = 150,
              skip=lambda a, b: False) -> list[dict]:
    """Every pair of spread spots that land on the SAME team (A and B), back or fade chosen on
    explore, graded at the close on extra/holdout. Vectorized: each spot's pick is computed once."""
    import numpy as np
    rows = [g for g in rows if spread_ok(g)]
    seasons = np.array([g["season"] for g in rows])
    hw = np.full(len(rows), np.nan)
    for i, g in enumerate(rows):
        v = g["margin"] + g["close_spread"]
        if v != 0:
            hw[i] = 1.0 if v > 0 else 0.0
    picks = []
    for sp in spots:
        arr = np.zeros(len(rows), dtype=np.int8)
        for i, g in enumerate(rows):
            try:
                p = sp.pick(g)
            except (TypeError, KeyError):
                p = None
            arr[i] = 1 if p == "h" else -1 if p == "a" else 0
        picks.append(arr)
    masks = {k: np.isin(seasons, list(getattr(split, k))) for k in ("explore", "extra", "holdout")}
    valid = ~np.isnan(hw)

    def grade(m, side_arr, back):
        sel = m & valid
        w = np.where(side_arr[sel] == 1, hw[sel], 1 - hw[sel])
        if not back:
            w = 1 - w
        n = int(sel.sum())
        return n, (float(w.mean()) if n else None)

    res = []
    for i in range(len(spots)):
        for j in range(i + 1, len(spots)):
            if skip(spots[i], spots[j]):
                continue
            both = (picks[i] == picks[j]) & (picks[i] != 0)
            n, w = grade(both & masks["explore"], picks[i], True)
            if n < min_n:
                continue
            back = w >= 0.5
            w = w if back else 1 - w
            xn, xw = grade(both & masks["extra"], picks[i], back)
            hn, hwr = grade(both & masks["holdout"], picks[i], back)
            res.append({"group": "pair", "spot": f"{spots[i].name} & {spots[j].name}", "market": "spread",
                        "bet": "back team in spot" if back else "fade team in spot", "idea": "",
                        "ex_n": n, "ex_win": w, "ex_roi": w * (100 / 110) - (1 - w), "p": p_one_sided(w, n),
                        "x_n": xn, "x_win": xw, "x_roi": None if xw is None else xw * (100 / 110) - (1 - xw),
                        "ho_n": hn, "ho_win": hwr, "ho_roi": None if hwr is None else hwr * (100 / 110) - (1 - hwr),
                        "ho_roi_px": None, "ho_clv": None, "open_n": None, "open_win": None, "open_roi_px": None,
                        "open_clv": None})
    bh(res, tests_per=2)
    for r in res:
        r["label"] = label(r)
    return res
