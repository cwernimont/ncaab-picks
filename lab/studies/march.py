"""March: NCAA rounds, conference tournaments, and what the Model should change. Issue #6.

    python -m lab.studies.march            # betting tests (spreads and totals)
    python -m lab.studies.march --model    # tournament module: model residuals, pace, seeds

Data: every game-log game from Feb 24 to Apr 10, tagged by event from ESPN scoreboard notes
(conference tournament, NCAA round, other postseason) in lab/studies/march_data.py. Pre-2026
neutral-site closes are re-derived from the ESPN summary moneylines, so the sign-flip trap in
lab/findings/2026-12-18-situations-and-market.md does not apply. Lines: 2015-2023 consensus
closes (no prices, graded at -110), 2026 DraftKings (open and close, real prices). 2020 had no
postseason, 2024-25 have no lines.

Split. NCAA round rules came from 2022-23 (PR #20): explore = 2015-2023, holdout = 2026.
Conference-tournament rules were found on DraftKings 2026 (situations study), so for them
2015-2023 is the unseen sample and 2026 is the in-sample row; the table says which is which.
"""
import argparse
import math
import statistics as st
from collections import defaultdict
from datetime import date

from quant.data import gamelog
from quant.data.ratings import League, Rating, possessions
from quant.model.core import project

from lab.studies import march_data

EXPLORE = (2015, 2016, 2017, 2018, 2019, 2021, 2022, 2023)
HOLDOUT = (2026,)


# ---------- context ----------

def add_context(rows: list[dict]) -> None:
    """Rest days and straight days played for both teams, from every game in the season log."""
    by_season = defaultdict(list)
    for g in rows:
        by_season[g["season"]].append(g)
    for s, gs in by_season.items():
        dates = defaultdict(set)
        for r in gamelog.load(s):
            dates[r["home"]].add(r["date"])
            dates[r["away"]].add(r["date"])
        played = {t: sorted(date.fromisoformat(d) for d in ds) for t, ds in dates.items()}
        for g in gs:
            d = date.fromisoformat(g["date"])
            for side, team in (("h", g["home"]), ("a", g["away"])):
                before = [x for x in played[team] if x < d]
                g[f"{side}_rest"] = (d - before[-1]).days if before else None
                run, k = 1, len(before) - 1
                while k >= 0 and (d - before[k]).days == run:
                    run, k = run + 1, k - 1
                g[f"{side}_run"] = run  # 1 = first day of a run, 2 = second straight day, ...


def add_model(rows: list[dict]) -> None:
    """Our raw projection from that morning's ratings (lab/studies/model_daily.py cache)."""
    from lab.studies.model_daily import games
    seasons = sorted({g["season"] for g in rows})
    daily = {r["game_id"]: r for r in games(seasons)}
    for g in rows:
        m = daily.get(g["game_id"])
        if not m:
            continue
        h = Rating(g["home"], "", "", 0, m["h_o"], m["h_d"], m["h_t"], 0)
        a = Rating(g["away"], "", "", 0, m["a_o"], m["a_d"], m["a_t"], 0)
        p = project(h, a, League(m["lg_eff"], m["lg_tempo"]), bool(g["neutral"]))
        g["proj_margin"], g["proj_total"], g["proj_poss"] = p.margin, p.total, p.poss
        g["poss"] = (possessions(g, "h") + possessions(g, "a")) / 2 * 40 / (40 + 5 * (g["periods"] - 2))


# ---------- grading ----------

def payout(price):
    p = price if price else -110.0
    return 100 / -p if p < 0 else p / 100


def bet(g, side, line="close"):
    """+1 win, -1 loss, 0 push, None no line; with profit at the real price (or -110)."""
    if side in ("h", "a"):
        spread = g["spread"] if line == "close" else g.get("open_spread")
        if spread is None:
            return None
        v = (g["h_pts"] - g["a_pts"] + spread) * (1 if side == "h" else -1)
        price = g.get(f"{line}_{'home' if side == 'h' else 'away'}_price") if g["book"] == "DraftKings" else None
    else:
        total = g["close_total"] if line == "close" else g.get("open_total")
        if not total:  # a few logged totals are 0
            return None
        v = (g["h_pts"] + g["a_pts"] - total) * (1 if side == "o" else -1)
        price = g.get(f"{line}_{'over' if side == 'o' else 'under'}_price") if g["book"] == "DraftKings" else None
    res = (v > 0) - (v < 0)
    return res, (payout(price) if res > 0 else -1.0 if res < 0 else 0.0), price is not None


def wilson(w, n):
    if not n:
        return (0, 0)
    p, z = w / n, 1.96
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def summary(results):
    w = sum(r[0] > 0 for r in results)
    lo = sum(r[0] < 0 for r in results)
    n = w + lo
    out = {"w": w, "l": lo, "p": len(results) - n, "n": n,
           "pct": w / n if n else None, "ci": wilson(w, n),
           "units": sum(r[1] for r in results),
           "priced": all(r[2] for r in results) and bool(results)}
    out["roi"] = out["units"] / len(results) if results else None
    z = (w - n / 2) / math.sqrt(n / 4) if n else 0
    out["p_one"] = math.erfc(z / math.sqrt(2)) / 2
    return out


def fmt(s):
    if not s["n"]:
        return "n=0"
    lo, hi = s["ci"]
    roi = f"{s['roi']:+.1%}{'' if s['priced'] else ' @-110'}"
    return f"{s['w']}-{s['l']}-{s['p']} {s['pct']:.1%} ({lo:.0%}-{hi:.0%}) ROI {roi}"


# ---------- the rules ----------

def fav(g):
    s = g["spread"]
    return None if not s else ("h" if s < 0 else "a")


def other(side):
    return {"h": "a", "a": "h", "o": "u", "u": "o"}[side]


def seed(g, side):
    return g.get(f"{side}_seed")


def r32_fade(g):
    if g.get("open_spread") is None or g["spread"] is None or g["open_spread"] == g["spread"]:
        return None
    return "a" if g["spread"] < g["open_spread"] else "h"  # market moved to home -> take away


def run_rest(g, side):
    o = other(side)
    return g[f"{side}_run"] >= 2 and (g[f"{o}_rest"] or 0) >= 2


RULES = [
    # (id, label, kind filter, picker -> side or None, origin of the hypothesis)
    ("ncaa_r64_under", "NCAA R64: under", lambda g: g["kind"] == "ncaa" and g["round"] == "R64",
     lambda g: "u", "2022-23"),
    ("ncaa_r32_fade_move", "NCAA R32: fade the open-to-close move (DK only)",
     lambda g: g["kind"] == "ncaa" and g["round"] == "R32", r32_fade, "2022-23"),
    ("ncaa_e8_fav_seed24", "NCAA E8: favorite seeded 2-4", lambda g: g["kind"] == "ncaa" and g["round"] == "E8",
     lambda g: fav(g) if fav(g) and seed(g, fav(g)) in (2, 3, 4) else None, "2022-23"),
    ("ncaa_f4_fav", "NCAA Final Four and title: favorite",
     lambda g: g["kind"] == "ncaa" and g["round"] in ("F4", "Final"), fav, "2022-23"),
    ("ncaa_fav", "NCAA, all rounds: favorite", lambda g: g["kind"] == "ncaa", fav, "descriptive"),
    ("ncaa_under", "NCAA, all rounds: under", lambda g: g["kind"] == "ncaa", lambda g: "u", "descriptive"),
    ("ncaa_better_seed_dog", "NCAA: better seed getting points",
     lambda g: g["kind"] == "ncaa", lambda g: (fav(g) and seed(g, "h") and seed(g, "a") and
                                               seed(g, other(fav(g))) < seed(g, fav(g)) and other(fav(g))) or None,
     "descriptive"),
    ("conf_fav_fade", "Conf tourney: fade the favorite", lambda g: g["kind"] == "conf",
     lambda g: fav(g) and other(fav(g)), "DK 2026 (55.2%, n=268)"),
    ("conf_fav_fade_neutral", "Conf tourney, neutral site: fade the favorite",
     lambda g: g["kind"] == "conf" and g["neutral"], lambda g: fav(g) and other(fav(g)), "split of the above"),
    ("conf_fav_fade_campus", "Conf tourney, campus site: fade the favorite",
     lambda g: g["kind"] == "conf" and not g["neutral"], lambda g: fav(g) and other(fav(g)), "split of the above"),
    ("conf_fav10_fade", "Conf tourney: fade a 10+ favorite",
     lambda g: g["kind"] == "conf" and g["spread"] is not None and abs(g["spread"]) >= 10,
     lambda g: fav(g) and other(fav(g)), "situations study"),
    ("conf_b2b_back", "Conf tourney: back a team on its 2nd+ straight day vs a rested (2+ days) team",
     lambda g: g["kind"] == "conf",
     lambda g: ("h" if run_rest(g, "h") else "a" if run_rest(g, "a") else None), "DK 2026 (54.2%, n=118)"),
    ("conf_3rd_day_back", "Conf tourney: back a team on its 3rd+ straight day vs a team on its 1st",
     lambda g: g["kind"] == "conf",
     lambda g: ("h" if g["h_run"] >= 3 and g["a_run"] == 1 else "a" if g["a_run"] >= 3 and g["h_run"] == 1
                else None), "new"),
    ("conf_campus_home", "Conf tourney, campus site: back the home team",
     lambda g: g["kind"] == "conf" and not g["neutral"], lambda g: "h", "new"),
    ("conf_neutral_home", "Conf tourney, neutral site: back ESPN's home side (usually the higher seed)",
     lambda g: g["kind"] == "conf" and g["neutral"], lambda g: "h", "new"),
    ("conf_under", "Conf tourney: under", lambda g: g["kind"] == "conf", lambda g: "u", "new"),
    ("conf_under_b2b", "Conf tourney: under when both teams are on 2nd+ straight day",
     lambda g: g["kind"] == "conf" and g["h_run"] >= 2 and g["a_run"] >= 2, lambda g: "u", "new"),
    ("post_fav", "NCAA + NIT/CBI/CIT: favorite", lambda g: g["kind"] in ("ncaa", "post_other"), fav,
     "situations study (54.5%, n=77)"),
    ("first_four_dog", "First Four: underdog", lambda g: g["kind"] == "first_four",
     lambda g: fav(g) and other(fav(g)), "new"),
]


def grade_rule(rows, pick, filt, seasons, line="close"):
    out, by = [], defaultdict(list)
    for g in rows:
        if g["season"] not in seasons or not filt(g):
            continue
        side = pick(g)
        if not side:
            continue
        r = bet(g, side, line)
        if r is None:
            continue
        out.append(r)
        by[g["season"]].append(r)
    return summary(out), {s: summary(v) for s, v in sorted(by.items())}


def betting(rows):
    print("Closes: 2015-2023 consensus with the sign re-derived from ESPN moneylines (-110), 2026 DraftKings (real prices).")
    print("Break-even at -110: 52.4%.\n")
    print(f"{'rule':<88} {'2015-2023':<44} {'2026 DK close':<44} {'2026 DK open':<40}")
    res = {}
    for rid, label, filt, pick, origin in RULES:
        ex, per = grade_rule(rows, pick, filt, EXPLORE)
        ho, _ = grade_rule(rows, pick, filt, HOLDOUT)
        op, _ = grade_rule(rows, pick, filt, HOLDOUT, "open") if rid != "ncaa_r32_fade_move" else (summary([]), {})
        res[rid] = {"label": label, "origin": origin, "explore": ex, "holdout": ho, "open": op, "per": per}
        print(f"{label + ' [' + origin + ']':<88} {fmt(ex):<44} {fmt(ho):<44} {fmt(op):<40}")
    print("\nConf-tourney unders by fatigue and round (post hoc splits of conf_under_b2b; not separate tests):")
    conf = [g for g in rows if g["kind"] == "conf"]
    splits = [("neither team played yesterday", lambda g: g["h_run"] == 1 and g["a_run"] == 1),
              ("exactly one played yesterday", lambda g: (g["h_run"] >= 2) != (g["a_run"] >= 2)),
              ("both on day 2", lambda g: g["h_run"] == 2 and g["a_run"] == 2),
              ("both on day 2+, one on day 3+", lambda g: min(g["h_run"], g["a_run"]) >= 2
               and max(g["h_run"], g["a_run"]) >= 3),
              ("semifinal, both on day 2+", lambda g: "semifinal" in g["round"].lower()
               and g["h_run"] >= 2 and g["a_run"] >= 2),
              ("final, both on day 2+", lambda g: g["round"].lower() in ("final", "championship")
               and g["h_run"] >= 2 and g["a_run"] >= 2)]
    for label, f in splits:
        ex, _ = grade_rule(conf, lambda g: "u", f, EXPLORE)
        ho, _ = grade_rule(conf, lambda g: "u", f, HOLDOUT)
        print(f"  {label:<34} {fmt(ex):<44} {fmt(ho)}")
    print("\nSeason by season (win %, n):")
    for rid, r in res.items():
        cells = " ".join(f"{s % 100:02d}:{v['pct']:.0%}/{v['n']}" for s, v in r["per"].items() if v["n"])
        print(f"  {rid:<24} {cells}")
    return res


# ---------- the tournament module (Model) ----------

def model(rows):
    rows = [g for g in rows if "proj_margin" in g]
    groups = {
        "Regular season, Feb 24+, campus": lambda g: g["kind"] == "regular" and not g["neutral"],
        "Regular season, Feb 24+, neutral": lambda g: g["kind"] == "regular" and g["neutral"],
        "Conf tourney, campus": lambda g: g["kind"] == "conf" and not g["neutral"],
        "Conf tourney, neutral": lambda g: g["kind"] == "conf" and g["neutral"],
        "NCAA (incl. First Four)": lambda g: g["kind"] in ("ncaa", "first_four"),
        "NIT/CBI/CIT": lambda g: g["kind"] == "post_other",
    }
    print("Our raw model (morning ratings, HCA 0 at neutral sites) against results. Seasons 2015-2026.")
    print("margin res = actual - projected home margin; total res = actual - projected total;")
    print("pace = actual possessions / projected; |miss| = mean abs margin miss; ATS = model side vs the checked close.\n")
    print(f"{'group':<36} {'n':>5} {'margin res':>11} {'total res':>10} {'pace':>6} {'|miss| model':>12} "
          f"{'|miss| close':>12} {'model ATS':>22}")
    out = {}
    for name, f in groups.items():
        gs = [g for g in rows if f(g)]
        if not gs:
            continue
        mr = [g["h_pts"] - g["a_pts"] - g["proj_margin"] for g in gs]
        tr = [g["h_pts"] + g["a_pts"] - g["proj_total"] for g in gs]
        pace = [g["poss"] / g["proj_poss"] for g in gs]
        lined = [g for g in gs if g["spread"] is not None]
        miss_m = st.mean(abs(g["h_pts"] - g["a_pts"] - g["proj_margin"]) for g in lined) if lined else float("nan")
        miss_c = st.mean(abs(g["h_pts"] - g["a_pts"] + g["spread"]) for g in lined) if lined else float("nan")
        ats = [bet(g, "h" if g["proj_margin"] + g["spread"] > 0 else "a") for g in lined
               if g["proj_margin"] + g["spread"] != 0]
        s = summary([a for a in ats if a])
        se = st.stdev(mr) / math.sqrt(len(mr))
        out[name] = {"n": len(gs), "margin_res": st.mean(mr), "margin_se": se, "total_res": st.mean(tr),
                     "total_se": st.stdev(tr) / math.sqrt(len(tr)), "pace": st.mean(pace),
                     "miss_model": miss_m, "miss_close": miss_c, "ats": s}
        print(f"{name:<36} {len(gs):>5} {st.mean(mr):>+7.2f}±{se:.2f} {st.mean(tr):>+6.2f}±{out[name]['total_se']:.1f} "
              f"{st.mean(pace):>6.3f} {miss_m:>12.2f} {miss_c:>12.2f} {s['pct'] or 0:>8.1%} (n={s['n']})")

    # Is it the tournament or the neutral floor? All games by month and site, 2016-2026.
    from lab.studies.model_daily import games
    by = defaultdict(list)
    for m in games(sorted({g["season"] for g in rows} - {2015})):
        if m["season_day"] < 14 or int(m["date"][5:7]) not in (11, 12, 3):
            continue
        h = Rating("", "", "", 0, m["h_o"], m["h_d"], m["h_t"], 0)
        a = Rating("", "", "", 0, m["a_o"], m["a_d"], m["a_t"], 0)
        p = project(h, a, League(m["lg_eff"], m["lg_tempo"]), bool(m["neutral"]))
        by[(int(m["date"][5:7]), "neutral" if m["neutral"] else "campus")].append(
            (m["total"] - p.total, m["close_total"] - p.total if m["close_total"] else None))
    print("\nTotals, actual - model and close - model, all D1 games after day 14 (2016-2026):")
    for (mo, site), v in sorted(by.items(), key=lambda kv: ((kv[0][0] - 8) % 12, kv[0][1])):
        a = [x for x, _ in v]
        c = [y for _, y in v if y is not None]
        print(f"  {['', 'Jan', 'Feb', 'Mar', '', '', '', '', '', '', '', 'Nov', 'Dec'][mo]} {site:<8} n={len(a):>6}"
              f"  actual-model {st.mean(a):+.2f}±{st.stdev(a) / math.sqrt(len(a)):.2f}"
              f"  close-model {st.mean(c) if c else float('nan'):+.2f} (n={len(c)})")

    # Totals: does the close already know about the tournament pace?
    print("\nTotals: actual - close and model - close (points), by event:")
    for name, f in groups.items():
        gs = [g for g in rows if f(g) and g["close_total"]]
        if not gs:
            continue
        a = [g["h_pts"] + g["a_pts"] - g["close_total"] for g in gs]
        m = [g["proj_total"] - g["close_total"] for g in gs]
        print(f"  {name:<36} n={len(gs):>5}  actual-close {st.mean(a):+.2f}±{st.stdev(a) / math.sqrt(len(a)):.2f}"
              f"  model-close {st.mean(m):+.2f}")

    # Seeds: do they explain anything the ratings and the line don't?
    print("\nSeeds (NCAA, retrospective only):")
    ncaa = [g for g in rows if g["kind"] == "ncaa" and g.get("h_seed") and g.get("a_seed")]
    for label, key in (("model residual", lambda g: g["h_pts"] - g["a_pts"] - g["proj_margin"]),
                       ("cover margin vs close", lambda g: g["h_pts"] - g["a_pts"] + g["spread"])):
        xs = [(g["a_seed"] - g["h_seed"], key(g)) for g in ncaa if g["spread"] is not None]
        b, se, n = ols_slope(xs)
        print(f"  {label:<24} per seed line of advantage: {b:+.2f} pts ± {se:.2f} (n={n})")
    gap = [(g["a_seed"] - g["h_seed"], g["proj_margin"] + (g["spread"] or 0)) for g in ncaa if g["spread"] is not None]
    b, se, n = ols_slope(gap)
    print(f"  {'model minus market':<24} per seed line of advantage: {b:+.2f} pts ± {se:.2f} (n={n})"
          "  (positive: our model likes better seeds more than the market does)")
    return out


def ols_slope(xy):
    n = len(xy)
    if n < 3:
        return float("nan"), float("nan"), n
    mx = st.mean(x for x, _ in xy)
    my = st.mean(y for _, y in xy)
    sxx = sum((x - mx) ** 2 for x, _ in xy)
    b = sum((x - mx) * (y - my) for x, y in xy) / sxx
    res = [y - my - b * (x - mx) for x, y in xy]
    se = math.sqrt(sum(r * r for r in res) / (n - 2) / sxx)
    return b, se, n


def load():
    rows = march_data.load()
    add_context(rows)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", action="store_true", help="tournament module: model residuals, pace, seeds")
    args = ap.parse_args()
    rows = load()
    if args.model:
        add_model(rows)
        model(rows)
    else:
        betting(rows)


if __name__ == "__main__":
    main()
