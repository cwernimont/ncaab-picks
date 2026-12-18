"""Schedule spots: rest, travel, letdown, lookahead, revenge, March, last-game hangovers.

Ratings see a team's average strength; they don't see that it's playing its third game
in five days, its fifth straight road game, the night after an overtime upset, or two
days before the conference's best team comes to town. Each spot below picks out the team
in the situation; the EXPLORE seasons decide whether to back or fade it (or over/under for
totals), and that one choice is graded on seasons the choice never saw.

    python -m lab.studies.situations                 # explore 2015-2022, 2023 shown apart, holdout 2026-2027
    python -m lab.studies.situations --refresh       # rebuild the cached context

Writes lab/out/situations_spread.csv and situations_total.csv. Break-even at -110: 52.38%.
"""
import argparse

from lab.studies.spots import Spot, Split, evaluate, games, pair_scan, report

SPLIT = Split(explore=set(range(2015, 2023)), extra={2023}, holdout={2026, 2027})


def one(cond):
    """Spot on the one team meeting cond(team_ctx, opp_ctx, game); None if both or neither do."""
    def pick(g):
        h = bool(cond(g["h"], g["a"], g))
        a = bool(cond(g["a"], g["h"], g))
        return "h" if h and not a else "a" if a and not h else None
    return pick


def nz(x, default=0):
    return default if x is None else x


def fav(g):
    return "h" if g["close_spread"] < 0 else "a" if g["close_spread"] > 0 else None


def own_spread(t, g):
    return g["close_spread"] * (1 if t is g["h"] else -1)


def conf_tourney(g):
    return g["month"] == 3 and g["neutral"] and g["conf_game"]


def postseason(g):
    return g["month"] in (3, 4) and g["neutral"] and not g["conf_game"]


def S(name, cond, idea="", group="schedule"):
    return Spot(name, "spread", one(cond), group, idea)


SPREAD = [
    # --- rest and fatigue
    S("rest edge 3+ days", lambda t, o, g: t["rest"] is not None and o["rest"] is not None and t["rest"] - o["rest"] >= 3,
      "rested team vs tired one", "rest"),
    S("back-to-back vs rested opp", lambda t, o, g: t["rest"] == 1 and nz(o["rest"], 0) >= 2, "fatigue", "rest"),
    S("3rd game in 5 days vs fresher", lambda t, o, g: t["g4"] >= 2 and o["g4"] <= 1, "fatigue", "rest"),
    S("4+ games in 7 days", lambda t, o, g: t["g7"] >= 4 and o["g7"] <= 3, "fatigue", "rest"),
    S("layoff 8+ days vs opp rest <=4", lambda t, o, g: nz(t["rest"]) >= 8 and o["rest"] is not None and o["rest"] <= 4,
      "rust after exams/holidays", "rest"),
    S("layoff 10+ days (any opp)", lambda t, o, g: nz(t["rest"]) >= 10 and nz(o["rest"]) < 10, "rust", "rest"),
    S("layoff 8+ days, at home", lambda t, o, g: nz(t["rest"]) >= 8 and t["venue"] == 1 and nz(o["rest"]) < 8,
      "rust vs home comfort", "rest"),
    S("short rest (<=2) on the road vs rested home", lambda t, o, g: t["venue"] == -1 and nz(t["rest"], 9) <= 2
      and nz(o["rest"]) >= 4, "travel + fatigue", "rest"),
    S("more games played (5+) late season", lambda t, o, g: g["month"] in (2, 3) and t["g"] - o["g"] >= 5,
      "wear and tear", "rest"),
    # --- travel (approximate: consecutive games away from home)
    S("4th+ straight game away", lambda t, o, g: t["venue"] != 1 and t["road_before"] >= 3, "road fatigue", "travel"),
    S("3rd+ straight true road game", lambda t, o, g: t["venue"] == -1 and t["road_before"] >= 2, "road fatigue", "travel"),
    S("home after 3+ away", lambda t, o, g: t["venue"] == 1 and t["road_before"] >= 3, "home after long trip", "travel"),
    S("home after 2 away", lambda t, o, g: t["venue"] == 1 and t["road_before"] == 2, "home after trip", "travel"),
    S("4th+ straight home game", lambda t, o, g: t["venue"] == 1 and t["home_before"] >= 3, "comfortable homestand", "travel"),
    S("home after neutral-site event", lambda t, o, g: t["venue"] == 1 and t.get("last_venue") == 0,
      "back from a holiday tournament", "travel"),
    S("road b2b after home game", lambda t, o, g: t["venue"] == -1 and t["rest"] == 1 and t.get("last_venue") == 1,
      "quick turnaround with travel", "travel"),
    # --- last result: letdown, bounce-back, overreaction
    S("letdown after upset win (dog 7+)", lambda t, o, g: t.get("last_upset_win") == 1, "public overrates the upset", "last"),
    S("after upset loss (fav 7+)", lambda t, o, g: t.get("last_upset_loss") == 1, "bounce-back / overreaction", "last"),
    S("after blowout loss 25+", lambda t, o, g: nz(t.get("last_margin")) <= -25, "overreaction to a blowout", "last"),
    S("after blowout win 25+", lambda t, o, g: nz(t.get("last_margin")) >= 25, "overreaction to a blowout", "last"),
    S("after OT game (opp not)", lambda t, o, g: t.get("last_ot") == 1 and not o.get("last_ot"), "fatigue", "last"),
    S("after OT game, rest <=2", lambda t, o, g: t.get("last_ot") == 1 and nz(t["rest"], 9) <= 2, "fatigue", "last"),
    S("beat the number by 20+ last game", lambda t, o, g: nz(t.get("last_cover")) >= 20, "market overreacts", "last"),
    S("missed the number by 20+ last game", lambda t, o, g: nz(t.get("last_cover")) <= -20, "market overreacts", "last"),
    S("last 3 covers sum >= +30", lambda t, o, g: nz(t.get("last3_cover")) >= 30, "hot ATS team overpriced", "last"),
    S("last 3 covers sum <= -30", lambda t, o, g: t.get("last3_cover") is not None and t["last3_cover"] <= -30,
      "cold ATS team underpriced", "last"),
    S("ATS streak 4+ covers", lambda t, o, g: t["ats_streak"] >= 4, "streak chasing", "last"),
    S("ATS streak 4+ non-covers", lambda t, o, g: t["ats_streak"] <= -4, "streak chasing", "last"),
    S("win streak 7+", lambda t, o, g: t["streak"] >= 7, "public loves streaks", "last"),
    S("losing streak 5+", lambda t, o, g: t["streak"] <= -5, "public hates streaks", "last"),
    S("hot from 3 last game (+4 makes vs norm)", lambda t, o, g: nz(t.get("last_tp_luck")) >= 4,
      "result driven by shooting luck", "luck"),
    S("cold from 3 last game (-4 makes)", lambda t, o, g: nz(t.get("last_tp_luck")) <= -4, "shooting luck", "luck"),
    S("opp torched us from 3 last game", lambda t, o, g: nz(t.get("last_opp_tp_luck")) >= 4 and nz(t.get("last_margin")) < 0,
      "lost to opponent's luck", "luck"),
    S("FT luck last game (+5 vs 70%)", lambda t, o, g: nz(t.get("last_ft_luck")) >= 5, "free-throw luck", "luck"),
    S("blew a 15+ lead and lost last game", lambda t, o, g: t.get("last_blew_lead") == 1, "emotional hangover", "last"),
    S("came back from 15+ down to win last game", lambda t, o, g: t.get("last_comeback") == 1, "emotional high", "last"),
    S("2+ technicals last game", lambda t, o, g: nz(t.get("last_tech")) >= 2, "emotional / discipline", "last"),
    S("whistled hard last game (+8 fouls)", lambda t, o, g: nz(t.get("last_pf_diff")) >= 8, "refs/aggression", "last"),
    # --- lookahead / sandwich
    S("lookahead: fav 8+, strong next opp within 3 days",
      lambda t, o, g: own_spread(t, g) <= -8 and nz(t.get("next_opp_strength"), -99) >= 10 and nz(t.get("days_to_next"), 9) <= 3,
      "focus on the next one", "lookahead"),
    S("lookahead: next opp 10+ pts stronger than this one",
      lambda t, o, g: t.get("next_opp_strength") is not None and o["strength"] is not None
      and t["next_opp_strength"] - o["strength"] >= 10 and t["days_to_next"] <= 4, "lookahead", "lookahead"),
    S("sandwich: strong last & next, weak today",
      lambda t, o, g: nz(t.get("last_opp_strength"), -99) >= 8 and nz(t.get("next_opp_strength"), -99) >= 8
      and o["strength"] is not None and o["strength"] <= 0, "trap game", "lookahead"),
    S("after beating a strong team (opp str 10+)", lambda t, o, g: nz(t.get("last_opp_strength"), -99) >= 10
      and nz(t.get("last_margin")) > 0, "letdown after a big win", "lookahead"),
    # --- revenge and rematches
    S("revenge: lost 1st meeting", lambda t, o, g: t["meeting"] == 2 and nz(t["prev_meet_margin"]) < 0, "revenge", "revenge"),
    S("revenge: lost 1st meeting by 15+", lambda t, o, g: t["meeting"] == 2 and nz(t["prev_meet_margin"]) <= -15,
      "revenge + market overreaction", "revenge"),
    S("revenge: lost at home, now away", lambda t, o, g: t["meeting"] == 2 and nz(t["prev_meet_margin"]) < 0
      and t["prev_meet_venue"] == 1 and t["venue"] == -1, "revenge on the road", "revenge"),
    S("revenge: lost 1st meeting as a favorite",
      lambda t, o, g: t["meeting"] == 2 and nz(t["prev_meet_margin"]) < 0 and nz(t["prev_meet_cover"]) < 0
      and nz(t["prev_meet_margin"]) - nz(t["prev_meet_cover"]) > 0, "embarrassed", "revenge"),
    S("3rd meeting: lost the last one", lambda t, o, g: t["meeting"] == 3 and nz(t["prev_meet_margin"]) < 0,
      "conf-tourney rematch", "revenge"),
    S("covered 1st meeting by 15+", lambda t, o, g: t["meeting"] == 2 and nz(t["prev_meet_cover"]) >= 15,
      "market adjusts too much to the first meeting", "revenge"),
    # --- calendar / tournaments (team = favorite or home)
    S("conf tourney: favorite", lambda t, o, g: conf_tourney(g) and own_spread(t, g) < 0, "", "march"),
    S("conf tourney: team on 2nd+ straight day", lambda t, o, g: conf_tourney(g) and t["rest"] == 1 and nz(o["rest"]) >= 2,
      "tournament fatigue (bye team rested)", "march"),
    S("conf tourney: fav 10+", lambda t, o, g: conf_tourney(g) and own_spread(t, g) <= -10, "", "march"),
    S("postseason: favorite", lambda t, o, g: postseason(g) and own_spread(t, g) < 0, "", "march"),
    S("postseason: better record team is dog", lambda t, o, g: postseason(g) and own_spread(t, g) > 0
      and nz(t["strength"]) > nz(o["strength"]), "", "march"),
    S("March home team (regular season)", lambda t, o, g: g["month"] == 3 and t["venue"] == 1, "senior night etc.", "march"),
    S("last regular-season home game (Feb/Mar, next game neutral)",
      lambda t, o, g: g["month"] in (2, 3) and t["venue"] == 1 and t.get("next_venue") == 0, "senior day", "march"),
    S("first 3 weeks: home team", lambda t, o, g: g["season_day"] <= 21 and t["venue"] == 1, "early lines", "calendar"),
    S("Dec 26-Jan 3: home team", lambda t, o, g: t["venue"] == 1 and (g["date"][5:] >= "12-26" or g["date"][5:] <= "01-03"),
      "holiday", "calendar"),
    S("Saturday home team", lambda t, o, g: g["weekday"] == 5 and t["venue"] == 1, "public day", "calendar"),
    S("Monday home team", lambda t, o, g: g["weekday"] == 0 and t["venue"] == 1, "", "calendar"),
    S("big slate (100+ games): home dog", lambda t, o, g: g["slate"] >= 100 and t["venue"] == 1 and own_spread(t, g) > 0,
      "books spread thin", "calendar"),
    S("small slate (<=15): home team", lambda t, o, g: g["slate"] <= 15 and t["venue"] == 1, "everyone sees this game", "calendar"),
    S("team's 1st game of season", lambda t, o, g: t["g"] == 0 and o["g"] >= 1, "unknown roster", "calendar"),
]


# Market modifiers, used only in the pair scan ("back-to-back AND a home dog").
MODIFIERS = [
    S("is favorite", lambda t, o, g: own_spread(t, g) < 0, group="mod"),
    S("is dog", lambda t, o, g: own_spread(t, g) > 0, group="mod"),
    S("is fav 10+", lambda t, o, g: own_spread(t, g) <= -10, group="mod"),
    S("is dog 10+", lambda t, o, g: own_spread(t, g) >= 10, group="mod"),
    S("is home", lambda t, o, g: t["venue"] == 1, group="mod"),
    S("is on the road", lambda t, o, g: t["venue"] == -1, group="mod"),
    S("in conference play", lambda t, o, g: g["conf_game"], group="mod"),
]


def T(name, cond, idea="", group="totals"):
    return Spot(name, "total", cond, group, idea)


def both(f):
    return lambda g: f(g["h"]) and f(g["a"])


def either(f):
    return lambda g: f(g["h"]) or f(g["a"])


TOTALS = [
    T("both teams on rest <=2", both(lambda t: nz(t["rest"], 9) <= 2), "tired legs"),
    T("either team back-to-back", either(lambda t: t["rest"] == 1), "tired legs"),
    T("both rested 5+", both(lambda t: nz(t["rest"]) >= 5), "rust"),
    T("either team 3rd game in 5 days", either(lambda t: t["g4"] >= 2), "tired legs"),
    T("either team's last game OT", either(lambda t: t.get("last_ot") == 1), "fatigue / recency"),
    T("both last-3 overs sum >= +30", both(lambda t: nz(t.get("last3_over")) >= 30), "overreaction to overs"),
    T("both last-3 overs sum <= -30", both(lambda t: t.get("last3_over") is not None and t["last3_over"] <= -30), "under streak"),
    T("either last-3 overs >= +40", either(lambda t: nz(t.get("last3_over")) >= 40), "overreaction"),
    T("both hot from 3 last game (sum luck >= 6)", lambda g: nz(g["h"].get("last_tp_luck")) + nz(g["a"].get("last_tp_luck")) >= 6,
      "shooting luck"),
    T("both cold from 3 last game (sum <= -6)", lambda g: nz(g["h"].get("last_tp_luck")) + nz(g["a"].get("last_tp_luck")) <= -6,
      "shooting luck"),
    T("conference tournament", conf_tourney, "tighter games"),
    T("postseason (neutral non-conf Mar/Apr)", postseason, "big arenas, nerves"),
    T("March, any", lambda g: g["month"] == 3),
    T("first 3 weeks", lambda g: g["season_day"] <= 21, "early totals off last year"),
    T("November neutral-site", lambda g: g["month"] == 11 and g["neutral"], "holiday tournaments, odd arenas"),
    T("2nd meeting", lambda g: g["h"]["meeting"] == 2, "familiarity -> defense"),
    T("3rd meeting", lambda g: g["h"]["meeting"] == 3, "familiarity"),
    T("2nd meeting, 1st went 15+ over", lambda g: g["h"]["meeting"] == 2 and nz(g["h"]["prev_meet_over"]) >= 15,
      "market anchors on the first meeting"),
    T("2nd meeting, 1st went 15+ under", lambda g: g["h"]["meeting"] == 2 and g["h"]["prev_meet_over"] is not None
      and g["h"]["prev_meet_over"] <= -15, "market anchors"),
    T("Saturday", lambda g: g["weekday"] == 5, "public over money"),
    T("Dec 26-Jan 3", lambda g: g["date"][5:] >= "12-26" or g["date"][5:] <= "01-03", "holiday"),
    T("big slate (100+ games)", lambda g: g["slate"] >= 100),
    T("small slate (<=15 games)", lambda g: g["slate"] <= 15),
    T("both teams' last game blowout 25+", both(lambda t: abs(nz(t.get("last_margin"))) >= 25), "garbage-time scoring"),
    T("either team layoff 10+", either(lambda t: nz(t["rest"]) >= 10), "rust -> bad shooting"),
    T("lookahead fav (8+, strong next opp)", lambda g: any(
        own_spread(t, g) <= -8 and nz(t.get("next_opp_strength"), -99) >= 10 and nz(t.get("days_to_next"), 9) <= 3
        for t in (g["h"], g["a"])), "starters rest early"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--pairs", action="store_true", help="also scan every pair of spots (and market modifiers)")
    a = ap.parse_args()
    rows = [g for g in games(refresh=a.refresh) if g["close_spread"] is not None]
    seasons = sorted({g["season"] for g in rows})
    print(f"{len(rows)} games with a closing line, seasons {seasons}")
    for s in seasons:
        print(f"  {s}: {sum(g['season'] == s for g in rows)}", end="")
    print("\nExplore 2015-2022 picks the side; 2023 shown apart; holdout 2026-2027. Break-even 52.38%.")
    sp = evaluate(SPREAD, rows, SPLIT)
    report(sp, "schedule spots, spread", "situations_spread.csv")
    march = [s for s in SPREAD if s.group == "march"]
    dk = Split(explore={2026}, extra=set(), holdout={2027})
    report(evaluate(march, rows, dk, min_n=40), "March spots on DraftKings only (neutral-site consensus lines are "
           "unreliable; explore 2026, holdout 2027 has no March yet)", "situations_march_dk.csv")
    tt = evaluate(TOTALS, [g for g in rows if g["close_total"] is not None], SPLIT)
    report(tt, "schedule spots, totals", "situations_total.csv")
    if a.pairs:
        pool = [s for s in SPREAD if s.group != "march"] + MODIFIERS
        pr = pair_scan(pool, rows, SPLIT, skip=lambda x, y: x.group == "mod" and y.group == "mod")
        winners = sorted([r for r in pr if r["label"] != "-"], key=lambda r: r["p"])
        report(winners, f"pairs of spots on the same team ({len(pr)} pairs with 150+ explore games = "
               f"{2 * len(pr)} rules; q-values count all of them; only explore winners listed)", "situations_pairs.csv")
        holds = [r for r in winners if r["label"] == "HOLDS" and r["ho_n"] >= 200]
        print(f"  pairs beating 52.38% on explore: {len(winners)}; of those HOLDS with 200+ holdout games: {len(holds)}")


if __name__ == "__main__":
    main()
